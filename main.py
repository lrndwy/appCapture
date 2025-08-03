#!/usr/bin/env python3
"""
Android API Testing Tool dengan Scrcpy Integration
Tool untuk mengetest komunikasi API pada aplikasi Android APK
dengan monitoring network traffic dan integrasi scrcpy
"""

import subprocess
import threading
import json
import time
import re
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import requests

class AndroidAPITester:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Android API Testing Tool")
        self.root.geometry("1400x850")

        # Variables
        self.device_id = tk.StringVar()
        self.package_name = tk.StringVar()
        self.scrcpy_process = None
        self.logcat_process = None
        self.is_monitoring = False
        self.api_requests = []
        self.log_processing_lock = threading.Lock()

        # Setup GUI
        self.setup_gui()

        # Check dependencies
        self.check_dependencies()

    def check_dependencies(self):
        """Check if required tools are installed"""
        dependencies = ['adb', 'scrcpy']
        missing = []

        for dep in dependencies:
            try:
                cmd = [dep, 'version'] if dep == 'adb' else [dep, '--version']
                subprocess.run(cmd, capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            except (subprocess.CalledProcessError, FileNotFoundError):
                missing.append(dep)

        if missing:
            messagebox.showwarning(
                "Dependencies Missing",
                f"Please install: {', '.join(missing)} and ensure they are in your system's PATH.\n\n"
                "For Windows:\n"
                "- Download ADB from Android SDK Platform Tools\n"
                "- Download scrcpy from GitHub releases\n\n"
                "For Linux/Mac:\n"
                "- sudo apt install android-tools-adb scrcpy (Ubuntu)\n"
                "- brew install android-platform-tools scrcpy (Mac)"
            )

    def setup_gui(self):
        """Setup the main GUI"""
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)

        top_frame = ttk.Frame(main_frame)
        top_frame.pack(fill='x', pady=(0, 10))

        device_frame = ttk.LabelFrame(top_frame, text="1. Device Connection")
        device_frame.pack(side='left', fill='x', expand=True, padx=(0, 5))

        ttk.Label(device_frame, text="Device ID:").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        device_entry = ttk.Entry(device_frame, textvariable=self.device_id, width=25)
        device_entry.grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(device_frame, text="Detect", command=self.detect_devices).grid(row=0, column=2, padx=5, pady=5)
        ttk.Button(device_frame, text="Connect", command=self.connect_device).grid(row=0, column=3, padx=5, pady=5)

        app_frame = ttk.LabelFrame(top_frame, text="2. Application & Controls")
        app_frame.pack(side='left', fill='x', expand=True, padx=(5, 5))

        ttk.Label(app_frame, text="Package Name:").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        ttk.Entry(app_frame, textvariable=self.package_name, width=30).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(app_frame, text="Install APK", command=self.install_apk).grid(row=0, column=2, padx=5, pady=5)
        ttk.Button(app_frame, text="Launch App", command=self.launch_app).grid(row=0, column=3, padx=5, pady=5)

        control_frame = ttk.LabelFrame(top_frame, text="3. Monitoring")
        control_frame.pack(side='left', fill='x', expand=True, padx=(5, 0))

        ttk.Button(control_frame, text="Start Scrcpy", command=self.start_scrcpy).grid(row=0, column=0, padx=5, pady=5)
        ttk.Button(control_frame, text="Start API Monitoring", command=self.start_monitoring).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(control_frame, text="Stop Monitoring", command=self.stop_monitoring).grid(row=0, column=2, padx=5, pady=5)
        ttk.Button(control_frame, text="Clear Logs", command=self.clear_logs).grid(row=0, column=3, padx=5, pady=5)

        paned_window = ttk.PanedWindow(main_frame, orient='horizontal')
        paned_window.pack(fill='both', expand=True)

        tree_container = ttk.Frame(paned_window)
        paned_window.add(tree_container, weight=2)

        tree_frame = ttk.LabelFrame(tree_container, text="HTTP/HTTPS Traffic")
        tree_frame.pack(fill='both', expand=True)

        # --- DIUBAH: Menambahkan selectmode='extended' untuk mengizinkan multi-seleksi ---
        self.api_tree = ttk.Treeview(
            tree_frame,
            columns=('Timestamp', 'Method', 'Status', 'URL'),
            show='headings',
            selectmode='extended'
        )
        self.api_tree.heading('Timestamp', text='Timestamp')
        self.api_tree.heading('Method', text='Method')
        self.api_tree.heading('Status', text='Status')
        self.api_tree.heading('URL', text='URL')

        self.api_tree.column('Timestamp', width=120, anchor='w')
        self.api_tree.column('Method', width=70, anchor='center')
        self.api_tree.column('Status', width=70, anchor='center')
        self.api_tree.column('URL', width=400, anchor='w')

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.api_tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.api_tree.xview)
        self.api_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        vsb.pack(side='right', fill='y')
        hsb.pack(side='bottom', fill='x')
        self.api_tree.pack(side='left', fill='both', expand=True)

        self.api_tree.bind('<<TreeviewSelect>>', self.on_request_select)

        export_frame = ttk.Frame(tree_container)
        export_frame.pack(fill='x', side='bottom', pady=(5,0))
        # --- DIUBAH: Teks tombol diperbarui ---
        self.export_button = ttk.Button(export_frame, text="Export Selected Request(s)...", command=self.export_selected_request, state=tk.DISABLED)
        self.export_button.pack(side='left', padx=5, pady=2)

        details_frame = ttk.LabelFrame(paned_window, text="Request Details")
        paned_window.add(details_frame, weight=3)

        self.details_notebook = ttk.Notebook(details_frame)
        self.details_notebook.pack(fill='both', expand=True, padx=5, pady=5)

        req_tab = ttk.Frame(self.details_notebook)
        self.details_notebook.add(req_tab, text="Request Details")
        self.req_text = scrolledtext.ScrolledText(req_tab, wrap=tk.WORD, font=("Courier New", 10))
        self.req_text.pack(fill='both', expand=True)

        res_tab = ttk.Frame(self.details_notebook)
        self.details_notebook.add(res_tab, text="Response Details")
        self.res_text = scrolledtext.ScrolledText(res_tab, wrap=tk.WORD, font=("Courier New", 10))
        self.res_text.pack(fill='both', expand=True)

        other_logs_tab = ttk.Frame(self.details_notebook)
        self.details_notebook.add(other_logs_tab, text="Raw Logcat")
        self.app_text = scrolledtext.ScrolledText(other_logs_tab, wrap=tk.WORD)
        self.app_text.pack(fill='both', expand=True)

        self.status_var = tk.StringVar()
        self.status_var.set("Ready")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief='sunken', anchor='w')
        status_bar.pack(fill='x', side='bottom')

    def _parse_log_line(self, log_line: str) -> Optional[Dict]:
        url_match = re.search(r'https?://[^\s/$.?#][^\s]*', log_line)
        if not url_match:
            return None
        url = url_match.group(0).strip()
        method_match = re.search(r'\b(GET|POST|PUT|DELETE|HEAD|OPTIONS|PATCH)\b', log_line, re.IGNORECASE)
        method = method_match.group(0).upper() if method_match else "UNKNOWN"
        status_match = re.search(r'(?i)(status code|response code|status|code=)\s*[:=]\s*(\d{3})', log_line)
        status = status_match.group(2) if status_match else "---"
        body = None
        json_match = re.search(r'(\{.*\}|\[.*\])', log_line)
        if json_match:
            try:
                parsed_json = json.loads(json_match.group(0))
                body = json.dumps(parsed_json, indent=2)
            except json.JSONDecodeError:
                body = f"Invalid JSON detected:\n{json_match.group(0)}"
        is_request_log = any(k in log_line.lower() for k in ['request', '-->', 'sending'])
        is_response_log = any(k in log_line.lower() for k in ['response', '<--', 'received', 'status code'])
        log_type = "unknown"
        if status != "---" or is_response_log:
            log_type = "response"
        elif is_request_log:
            log_type = "request"
        return {'url': url, 'method': method, 'status': status, 'body': body, 'log_type': log_type, 'full_log': log_line}

    def _process_log_entry(self, parsed_info: Dict):
        with self.log_processing_lock:
            if parsed_info['log_type'] == 'response' and parsed_info['status'] != "---":
                for req in reversed(self.api_requests):
                    if req['url'] == parsed_info['url'] and req['status'] == "---":
                        req['status'] = parsed_info['status']
                        if req['method'] == 'UNKNOWN' and parsed_info['method'] != 'UNKNOWN':
                            req['method'] = parsed_info['method']
                        if parsed_info['body']:
                            req['response_body'] = parsed_info['body']
                        req['full_log'] += f"\n\n--- RESPONSE LOG ---\n{parsed_info['full_log']}"
                        self.api_tree.item(req['tree_id'], values=(req['timestamp'], req['method'], req['status'], req['url']))
                        self.refresh_details_if_selected(req['tree_id'])
                        return
            if any(req['url'] == parsed_info['url'] and req['request_body'] == parsed_info['body'] for req in self.api_requests[-2:]):
                return
            new_request = {
                'timestamp': datetime.now().strftime("%H:%M:%S.%f")[:-3], 'url': parsed_info['url'],
                'method': parsed_info['method'], 'status': "---",
                'request_body': parsed_info['body'] if parsed_info['log_type'] != 'response' else None,
                'response_body': parsed_info['body'] if parsed_info['log_type'] == 'response' else None,
                'full_log': parsed_info['full_log'], 'tree_id': None
            }
            item_id = self.api_tree.insert('', tk.END, values=(new_request['timestamp'], new_request['method'], new_request['status'], new_request['url']))
            new_request['tree_id'] = item_id
            self.api_requests.append(new_request)
            self.api_tree.see(item_id)

    def refresh_details_if_selected(self, item_id):
        if item_id in self.api_tree.selection():
            self.on_request_select(None)

    def on_request_select(self, event):
        selected_items = self.api_tree.selection()
        if not selected_items:
            self.export_button.config(state=tk.DISABLED)
            return
        self.export_button.config(state=tk.NORMAL)

        # --- DIUBAH: Hanya tampilkan detail untuk item pertama yang dipilih jika ada banyak ---
        first_selected_item_id = selected_items[0]
        selected_data = None
        with self.log_processing_lock:
            for req in self.api_requests:
                if req['tree_id'] == first_selected_item_id:
                    selected_data = req
                    break
        if not selected_data:
            return
        self.req_text.delete(1.0, tk.END)
        self.res_text.delete(1.0, tk.END)
        req_details = (f"URL: {selected_data.get('url', 'N/A')}\n"
                       f"Method: {selected_data.get('method', 'N/A')}\n"
                       f"Timestamp: {selected_data.get('timestamp', 'N/A')}\n"
                       f"-------------------- BODY --------------------\n")
        self.req_text.insert(tk.END, req_details)
        self.req_text.insert(tk.END, selected_data.get('request_body') or "No request body captured.")
        res_details = (f"Status Code: {selected_data.get('status', 'N/A')}\n"
                       f"-------------------- BODY --------------------\n")
        self.res_text.insert(tk.END, res_details)
        self.res_text.insert(tk.END, selected_data.get('response_body') or "Waiting for response or no response body captured.")

    # --- PERUBAHAN LOGIKA: Fungsi ini sekarang menangani ekspor tunggal dan ganda ---
    def export_selected_request(self):
        """Exports all currently selected requests to a single text or JSON file."""
        selected_ids = self.api_tree.selection()
        if not selected_ids:
            messagebox.showwarning("No Selection", "Please select one or more requests from the list to export.")
            return

        requests_to_export = []
        with self.log_processing_lock:
            # Buat peta untuk pencarian cepat
            data_map = {req['tree_id']: req for req in self.api_requests}
            for item_id in selected_ids:
                if item_id in data_map:
                    requests_to_export.append(data_map[item_id])

        if not requests_to_export:
            messagebox.showerror("Error", "Could not find data for the selected requests.")
            return

        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        default_filename = f"api_export_{ts}"

        filepath = filedialog.asksaveasfilename(
            initialfile=default_filename,
            defaultextension=".json",
            filetypes=[("JSON file", "*.json"), ("Text file", "*.txt"), ("All Files", "*.*")]
        )
        if not filepath:
            return

        try:
            if filepath.endswith('.json'):
                # Ekspor sebagai array JSON
                json_list = []
                for data in requests_to_export:
                    json_list.append({
                        "timestamp": data.get('timestamp'), "method": data.get('method'),
                        "url": data.get('url'), "status_code": data.get('status'),
                        "request": {"body": data.get('request_body')},
                        "response": {"body": data.get('response_body')},
                        "raw_logcat_entry": data.get('full_log')
                    })
                content = json.dumps(json_list, indent=4)
            else:
                # Ekspor sebagai file teks tunggal dengan pemisah
                text_blocks = []
                for data in requests_to_export:
                    req_body = data.get('request_body') or "N/A"
                    res_body = data.get('response_body') or "N/A"
                    block = (
                        f"Timestamp: {data.get('timestamp')}\n"
                        f"Method:    {data.get('method')}\n"
                        f"URL:       {data.get('url')}\n"
                        f"Status:    {data.get('status')}\n\n"
                        f"--- REQUEST BODY ---\n{req_body}\n\n"
                        f"--- RESPONSE BODY ---\n{res_body}\n"
                    )
                    text_blocks.append(block)
                separator = "\n" + "="*70 + "\n"
                content = separator.join(text_blocks)

            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)

            messagebox.showinfo("Success", f"{len(requests_to_export)} request(s) successfully exported to:\n{filepath}")

        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export requests: {e}")

    def monitor_logcat(self):
        try:
            subprocess.run(['adb', '-s', self.device_id.get(), 'logcat', '-c'], creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            cmd = ['adb', '-s', self.device_id.get(), 'logcat', '-v', 'brief']
            self.logcat_process = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1, universal_newlines=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0, encoding='utf-8', errors='ignore'
            )
            for line in iter(self.logcat_process.stdout.readline, ''):
                if not self.is_monitoring: break
                line = line.strip()
                if not line: continue
                parsed_data = self._parse_log_line(line)
                if parsed_data:
                    self.root.after(0, self._process_log_entry, parsed_data)
                self.log_app_message(line)
        except Exception as e:
            self.log_app_message(f"🚨 Error monitoring logcat: {e}")
        finally:
            if self.logcat_process: self.logcat_process.terminate()

    def detect_devices(self):
        try:
            result = subprocess.run(['adb', 'devices'], capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            devices = [line.split('\t')[0] for line in result.stdout.split('\n')[1:] if line.strip() and 'device' in line]
            if devices:
                self.device_id.set(devices[0])
                messagebox.showinfo("Devices Found", f"Found devices: {', '.join(devices)}\nSet to: {devices[0]}")
            else:
                messagebox.showwarning("No Devices", "No devices found. Please connect your device and enable USB debugging.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to detect devices. Is 'adb' in your PATH?\nError: {e}")

    def connect_device(self):
        if not self.device_id.get():
            messagebox.showwarning("No Device", "Please enter or detect a device ID first.")
            return
        try:
            result = subprocess.run(['adb', '-s', self.device_id.get(), 'get-state'], capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            if 'device' in result.stdout:
                self.status_var.set(f"Connected to {self.device_id.get()}")
                messagebox.showinfo("Connected", f"Successfully connected to {self.device_id.get()}")
            else:
                raise Exception(f"Device state: {result.stdout.strip()}")
        except Exception as e:
            messagebox.showerror("Connection Error", f"Failed to connect to {self.device_id.get()}:\n{e}")

    def install_apk(self):
        if not self.device_id.get():
            messagebox.showwarning("No Device", "Please connect to a device first.")
            return
        apk_path = filedialog.askopenfilename(title="Select APK file", filetypes=[("APK files", "*.apk")])
        if apk_path:
            self.status_var.set(f"Installing {os.path.basename(apk_path)}...")
            self.root.update_idletasks()
            try:
                result = subprocess.run(['adb', '-s', self.device_id.get(), 'install', '-r', apk_path], capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
                if 'Success' in result.stdout:
                    messagebox.showinfo("Success", "APK installed successfully!")
                    self.status_var.set("APK installed. Please enter package name if not set.")
                else:
                    raise Exception(result.stderr)
            except Exception as e:
                messagebox.showerror("Installation Error", f"Failed to install APK: {e}")
            finally:
                self.status_var.set(f"Connected to {self.device_id.get()}")

    def launch_app(self):
        if not self.device_id.get() or not self.package_name.get():
            messagebox.showwarning("Missing Info", "Please connect to a device and specify the package name.")
            return
        try:
            cmd = ['adb', '-s', self.device_id.get(), 'shell', 'monkey', '-p', self.package_name.get(), '-c', 'android.intent.category.LAUNCHER', '1']
            result = subprocess.run(cmd, capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            if "monkey" in result.stdout:
                self.status_var.set(f"Launched {self.package_name.get()}")
                messagebox.showinfo("Success", f"App {self.package_name.get()} launched!")
            else:
                raise Exception(result.stdout + result.stderr)
        except Exception as e:
            messagebox.showerror("Launch Error", f"Failed to launch app. Is the package name correct?\nError: {e}")

    def start_scrcpy(self):
        if not self.device_id.get():
            messagebox.showwarning("No Device", "Please connect to a device first.")
            return
        if self.scrcpy_process and self.scrcpy_process.poll() is None:
            messagebox.showinfo("Info", "Scrcpy is already running.")
            return
        try:
            self.scrcpy_process = subprocess.Popen(['scrcpy', '-s', self.device_id.get(), '--window-title', f'Device: {self.device_id.get()}'], creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            self.status_var.set("Scrcpy started")
        except FileNotFoundError:
             messagebox.showerror("Scrcpy Error", "scrcpy command not found. Please ensure it's installed and in your PATH.")
        except Exception as e:
            messagebox.showerror("Scrcpy Error", f"Failed to start scrcpy: {e}")

    def start_monitoring(self):
        if not self.device_id.get():
            messagebox.showwarning("No Device", "Please connect to a device first.")
            return
        if self.is_monitoring:
            messagebox.showinfo("Info", "Monitoring is already active.")
            return
        self.is_monitoring = True
        self.status_var.set("Monitoring API traffic via logcat...")
        threading.Thread(target=self.monitor_logcat, daemon=True).start()
        messagebox.showinfo("Success", "API monitoring started!")

    def stop_monitoring(self):
        if not self.is_monitoring:
            messagebox.showinfo("Info", "Monitoring is not running.")
            return
        self.is_monitoring = False
        if self.logcat_process: self.logcat_process.terminate()
        self.status_var.set("Monitoring stopped.")
        messagebox.showinfo("Success", "API monitoring stopped!")

    def log_app_message(self, message):
        def update_log():
            try:
                self.app_text.insert(tk.END, f"{message}\n")
                self.app_text.see(tk.END)
            except tk.TclError: pass
        self.root.after_idle(update_log)

    def clear_logs(self):
        with self.log_processing_lock:
            for item in self.api_tree.get_children(): self.api_tree.delete(item)
            self.req_text.delete(1.0, tk.END)
            self.res_text.delete(1.0, tk.END)
            self.app_text.delete(1.0, tk.END)
            self.api_requests.clear()
            self.export_button.config(state=tk.DISABLED)
        messagebox.showinfo("Success", "All logs cleared!")

    def run(self):
        def on_closing():
            if messagebox.askokcancel("Quit", "Do you want to quit?"):
                self.is_monitoring = False
                if self.scrcpy_process and self.scrcpy_process.poll() is None: self.scrcpy_process.terminate()
                if self.logcat_process and self.logcat_process.poll() is None: self.logcat_process.terminate()
                self.root.destroy()
        self.root.protocol("WM_DELETE_WINDOW", on_closing)
        self.root.mainloop()

class APITestHelper:
    @staticmethod
    def test_endpoint(url: str, method: str = 'GET', headers: Dict = None, data: Dict = None) -> Dict:
        try:
            response = requests.request(method.upper(), url, headers=headers, json=data, timeout=10)
            return {'status_code': response.status_code, 'headers': dict(response.headers), 'content': response.text, 'json': response.json() if 'application/json' in response.headers.get('content-type', '') else None, 'response_time': response.elapsed.total_seconds()}
        except requests.RequestException as e:
            return {'error': str(e)}

if __name__ == "__main__":
    print("Starting Android API Testing Tool...")
    print("Make sure you have ADB and Scrcpy installed and in your PATH.")
    print("Connect your Android device with USB debugging enabled.")
    print()
    app = AndroidAPITester()
    app.run()
