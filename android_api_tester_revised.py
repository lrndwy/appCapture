#!/usr/bin/env python3
"""
Android API Testing Tool v2.0
Alat untuk menguji komunikasi API pada aplikasi Android
dengan monitoring lalu lintas HTTP/HTTPS mendetail menggunakan Mitmproxy
dan integrasi scrcpy.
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

# Penting: Buat file ini di direktori yang sama!
MITM_ADDON_SCRIPT = "mitm_addon.py"

class AndroidAPITester:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Android API Testing Tool v2.0 (mitmproxy)")
        self.root.geometry("1400x900")

        # Variables
        self.device_id = tk.StringVar()
        self.package_name = tk.StringVar()
        self.scrcpy_process = None
        self.mitm_process = None
        self.is_monitoring = False
        self.api_flows = []  # Menyimpan data flow lengkap (request/response)

        # Setup GUI
        self.setup_gui()

        # Check dependencies
        self.check_dependencies()
        self.create_mitm_addon_script()

    def check_dependencies(self):
        """Memeriksa apakah tool yang dibutuhkan sudah terinstall"""
        dependencies = {'adb': 'Android Debug Bridge', 'scrcpy': 'Scrcpy', 'mitmdump': 'Mitmproxy'}
        missing = [name for name, desc in dependencies.items() if not self.is_tool_available(name)]

        if missing:
            messagebox.showwarning(
                "Dependencies Missing",
                f"Tolong install: {', '.join(missing)}\n\n"
                "Cara Install:\n"
                "- ADB & Scrcpy: Lihat instruksi pada versi sebelumnya.\n"
                "- Mitmproxy: jalankan 'pip install mitmproxy' di terminal Anda."
            )

    def is_tool_available(self, name):
        """Memeriksa apakah sebuah command ada di PATH."""
        try:
            devnull = open(os.devnull, 'w')
            subprocess.Popen([name, '--version'], stdout=devnull, stderr=devnull).communicate()
            return True
        except FileNotFoundError:
            return False

    def create_mitm_addon_script(self):
        """Membuat skrip addon untuk mitmproxy jika belum ada"""
        if not os.path.exists(MITM_ADDON_SCRIPT):
            addon_code = """
import json
import sys
from mitmproxy import http

class FlowPrinter:
    def response(self, flow: http.HTTPFlow):
        # Ekstrak data request
        request_data = {
            'method': flow.request.method,
            'url': flow.request.url,
            'headers': dict(flow.request.headers),
            'content': flow.request.get_text(strict=False),
        }

        # Ekstrak data response
        response_data = {
            'status_code': flow.response.status_code,
            'reason': flow.response.reason,
            'headers': dict(flow.response.headers),
            'content': flow.response.get_text(strict=False),
        }

        # Gabungkan dalam satu objek
        flow_log = {
            'request': request_data,
            'response': response_data,
            'timestamp': flow.request.timestamp_start,
        }

        # Cetak sebagai satu baris JSON ke stdout
        # sys.stdout.reconfigure(encoding='utf-8') # Uncomment if facing encoding issues on Windows
        print(json.dumps(flow_log))
        sys.stdout.flush()

addons = [FlowPrinter()]
"""
            with open(MITM_ADDON_SCRIPT, "w", encoding="utf-8") as f:
                f.write(addon_code)

    def setup_gui(self):
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)

        # Top controls frame
        top_controls = ttk.Frame(main_frame)
        top_controls.pack(fill='x', pady=(0, 10))

        # --- Kolom Kiri: Device & App ---
        left_column = ttk.Frame(top_controls)
        left_column.pack(side='left', fill='x', expand=True, padx=(0, 5))

        device_frame = ttk.LabelFrame(left_column, text="1. Device Connection")
        device_frame.pack(fill='x', pady=(0, 10))
        ttk.Label(device_frame, text="Device ID:").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        ttk.Entry(device_frame, textvariable=self.device_id, width=30).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(device_frame, text="Detect Devices", command=self.detect_devices).grid(row=0, column=2, padx=5, pady=5)

        app_frame = ttk.LabelFrame(left_column, text="2. Application Target")
        app_frame.pack(fill='x')
        ttk.Label(app_frame, text="Package Name:").grid(row=0, column=0, padx=5, pady=5, sticky='w')
        ttk.Entry(app_frame, textvariable=self.package_name, width=40).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(app_frame, text="Install APK", command=self.install_apk).grid(row=0, column=2, padx=5, pady=5)

        # --- Kolom Kanan: Controls ---
        right_column = ttk.Frame(top_controls)
        right_column.pack(side='left', fill='x', padx=(5, 0))

        control_frame = ttk.LabelFrame(right_column, text="3. Testing Controls")
        control_frame.pack(fill='x')

        ttk.Button(control_frame, text="Start Scrcpy", command=self.start_scrcpy).grid(row=0, column=0, padx=5, pady=5)
        ttk.Button(control_frame, text="Start API Monitoring", command=self.start_monitoring).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(control_frame, text="Stop Monitoring", command=self.stop_monitoring).grid(row=0, column=2, padx=5, pady=5)
        ttk.Button(control_frame, text="Clear Logs", command=self.clear_logs).grid(row=0, column=3, padx=5, pady=5)

        # --- Logs Frame (Main Area) ---
        logs_frame = ttk.LabelFrame(main_frame, text="HTTP/HTTPS Traffic Inspector")
        logs_frame.pack(fill='both', expand=True)

        paned_window = ttk.PanedWindow(logs_frame, orient=tk.VERTICAL)
        paned_window.pack(fill='both', expand=True, padx=5, pady=5)

        # Top pane: Treeview for summary
        tree_frame = ttk.Frame(paned_window)
        columns = ('#', 'method', 'status', 'url', 'time')
        self.api_tree = ttk.Treeview(tree_frame, columns=columns, show='headings')
        self.api_tree.heading('#', text='#')
        self.api_tree.heading('method', text='Method')
        self.api_tree.heading('status', text='Status')
        self.api_tree.heading('url', text='URL')
        self.api_tree.heading('time', text='Time')
        self.api_tree.column('#', width=50, stretch=False)
        self.api_tree.column('method', width=80, stretch=False)
        self.api_tree.column('status', width=80, stretch=False)
        self.api_tree.column('time', width=120, stretch=False)
        self.api_tree.bind('<<TreeviewSelect>>', self.show_flow_details)
        self.api_tree.pack(side='left', fill='both', expand=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.api_tree.yview)
        self.api_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')

        paned_window.add(tree_frame, weight=1)

        # Bottom pane: Notebook for details
        details_notebook = ttk.Notebook(paned_window)

        # Request Tab
        req_frame = ttk.Frame(details_notebook)
        self.req_text = scrolledtext.ScrolledText(req_frame, wrap=tk.WORD, font=("Courier New", 10))
        self.req_text.pack(fill='both', expand=True, padx=2, pady=2)
        details_notebook.add(req_frame, text='Request Details')

        # Response Tab
        res_frame = ttk.Frame(details_notebook)
        self.res_text = scrolledtext.ScrolledText(res_frame, wrap=tk.WORD, font=("Courier New", 10))
        self.res_text.pack(fill='both', expand=True, padx=2, pady=2)
        details_notebook.add(res_frame, text='Response Details')

        paned_window.add(details_notebook, weight=2)

        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(main_frame, textvariable=self.status_var, relief='sunken').pack(fill='x', side='bottom')

    def detect_devices(self):
        """Mendeteksi perangkat Android yang terhubung"""
        try:
            result = subprocess.run(['adb', 'devices'], capture_output=True, text=True, check=True, encoding='utf-8')
            devices = [line.split('\t')[0] for line in result.stdout.strip().split('\n')[1:] if 'device' in line]
            if devices:
                self.device_id.set(devices[0])
                self.status_var.set(f"Device found: {devices[0]}")
                messagebox.showinfo("Devices Found", f"Found devices: {', '.join(devices)}")
            else:
                self.status_var.set("No devices found.")
                messagebox.showwarning("No Devices", "No devices found. Please connect your Android device with USB Debugging enabled.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to detect devices. Is 'adb' in your PATH?\nError: {e}")

    def install_apk(self):
        """Menginstall file APK ke perangkat"""
        if not self.device_id.get():
            messagebox.showwarning("No Device", "Please connect to a device first.")
            return

        apk_path = filedialog.askopenfilename(title="Select APK file", filetypes=[("APK files", "*.apk")])
        if not apk_path: return

        try:
            self.status_var.set(f"Installing {os.path.basename(apk_path)}...")
            self.root.update_idletasks()
            subprocess.run(['adb', '-s', self.device_id.get(), 'install', '-r', apk_path], check=True, capture_output=True, text=True, encoding='utf-8')
            messagebox.showinfo("Success", "APK installed successfully!")

            # Try to extract package name
            try:
                aapt_result = subprocess.run(['aapt', 'dump', 'badging', apk_path], capture_output=True, text=True, encoding='utf-8')
                match = re.search(r"package: name='([^']*)'", aapt_result.stdout)
                if match:
                    self.package_name.set(match.group(1))
                    self.status_var.set(f"Ready. Package detected: {match.group(1)}")
            except FileNotFoundError:
                self.status_var.set("Ready. 'aapt' not found, please enter package name manually.")
            except Exception:
                self.status_var.set("Ready. Could not auto-detect package name.")
        except subprocess.CalledProcessError as e:
            messagebox.showerror("Installation Error", f"Failed to install APK:\n{e.stderr}")
        finally:
            if not self.package_name.get():
                self.status_var.set("Ready")

    def start_scrcpy(self):
        """Memulai scrcpy untuk mirroring perangkat"""
        if not self.device_id.get():
            messagebox.showwarning("No Device", "Please connect to a device first.")
            return

        if self.scrcpy_process and self.scrcpy_process.poll() is None:
            messagebox.showinfo("Info", "Scrcpy is already running.")
            return

        try:
            self.scrcpy_process = subprocess.Popen(['scrcpy', '-s', self.device_id.get()])
            self.status_var.set("Scrcpy started")
        except Exception as e:
            messagebox.showerror("Scrcpy Error", f"Failed to start scrcpy. Is it installed and in your PATH?\nError: {e}")

    def start_monitoring(self):
        """Memulai monitoring API dengan mitmproxy"""
        if self.is_monitoring:
            messagebox.showinfo("Info", "Monitoring is already active.")
            return

        self.is_monitoring = True
        self.status_var.set("Starting mitmproxy... Configure your device proxy settings.")

        try:
            cmd = ['mitmdump', '-q', '-s', MITM_ADDON_SCRIPT]
            self.mitm_process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', bufsize=1)

            threading.Thread(target=self.process_mitm_output, daemon=True).start()
            threading.Thread(target=self.process_mitm_errors, daemon=True).start()

            self.status_var.set("Monitoring active. Traffic from device will appear here.")
            messagebox.showinfo("Monitoring Started", "Mitmproxy is running on port 8080.\n\n"
                                                      "Pastikan Anda telah mengatur proxy di perangkat Android Anda ke IP PC ini.")
        except Exception as e:
            self.is_monitoring = False
            self.status_var.set("Error starting mitmproxy.")
            messagebox.showerror("Mitmproxy Error", f"Failed to start mitmproxy. Is it installed?\nError: {e}")

    def process_mitm_output(self):
        """Memproses output JSON dari stdout mitmproxy"""
        for line in iter(self.mitm_process.stdout.readline, ''):
            if not self.is_monitoring: break
            try:
                flow_data = json.loads(line)
                self.api_flows.append(flow_data)
                self.root.after(0, self.add_flow_to_tree, flow_data)
            except json.JSONDecodeError:
                continue # Ignore malformed lines

    def process_mitm_errors(self):
        """Menampilkan error dari stderr mitmproxy di status bar"""
        for line in iter(self.mitm_process.stderr.readline, ''):
            if not self.is_monitoring: break
            # Tampilkan pesan error di status bar untuk debugging
            self.root.after(0, self.status_var.set, f"Mitmproxy ERR: {line.strip()}")

    def add_flow_to_tree(self, flow_data):
        """Menambahkan ringkasan flow ke Treeview"""
        req = flow_data['request']
        res = flow_data['response']

        # Batasi URL agar tidak terlalu panjang di treeview
        url_display = req['url']
        if len(url_display) > 80:
            url_display = url_display[:77] + "..."

        values = (
            len(self.api_flows),
            req['method'],
            f"{res['status_code']} {res['reason']}",
            url_display,
            datetime.fromtimestamp(flow_data['timestamp']).strftime('%H:%M:%S')
        )
        self.api_tree.insert('', tk.END, values=values, iid=str(len(self.api_flows)-1))
        self.api_tree.yview_moveto(1) # Auto-scroll to bottom

    def show_flow_details(self, event):
        """Menampilkan detail request/response saat item di Treeview dipilih"""
        selected_items = self.api_tree.selection()
        if not selected_items: return

        item_id = int(selected_items[0])
        if item_id < len(self.api_flows):
            flow_data = self.api_flows[item_id]

            # Format and display Request
            self.req_text.delete(1.0, tk.END)
            self.format_and_display(self.req_text, flow_data['request'])

            # Format and display Response
            self.res_text.delete(1.0, tk.END)
            self.format_and_display(self.res_text, flow_data['response'])

    def format_and_display(self, text_widget, data):
        """Memformat dan menampilkan data HTTP di ScrolledText widget"""
        # Display Method and URL or Status
        if 'method' in data:
            text_widget.insert(tk.END, f"{data['method']} {data['url']}\n\n")
        else:
            text_widget.insert(tk.END, f"Status: {data['status_code']} {data['reason']}\n\n")

        # Display Headers
        text_widget.insert(tk.END, "--- HEADERS ---\n")
        for key, value in data['headers'].items():
            text_widget.insert(tk.END, f"{key}: {value}\n")

        # Display Body Content
        text_widget.insert(tk.END, "\n--- BODY ---\n")
        content = data.get('content')
        if content:
            try:
                # Coba format sebagai JSON jika memungkinkan
                json_body = json.loads(content)
                pretty_json = json.dumps(json_body, indent=2, ensure_ascii=False)
                text_widget.insert(tk.END, pretty_json)
            except (json.JSONDecodeError, TypeError):
                # Tampilkan sebagai teks biasa jika bukan JSON
                text_widget.insert(tk.END, content)
        else:
            text_widget.insert(tk.END, "[No Content]")

    def stop_monitoring(self):
        """Menghentikan monitoring API"""
        if not self.is_monitoring:
            messagebox.showinfo("Info", "Monitoring is not currently active.")
            return

        self.is_monitoring = False
        if self.mitm_process and self.mitm_process.poll() is None:
            self.mitm_process.terminate()
            self.mitm_process.wait() # Tunggu prosesnya benar-benar berhenti

        self.status_var.set("Monitoring stopped.")
        messagebox.showinfo("Success", "API monitoring stopped!")

    def clear_logs(self):
        """Membersihkan semua tampilan log dan data tersimpan"""
        self.api_tree.delete(*self.api_tree.get_children())
        self.req_text.delete(1.0, tk.END)
        self.res_text.delete(1.0, tk.END)
        self.api_flows.clear()
        self.status_var.set("Logs cleared.")

    def on_closing(self):
        """Fungsi cleanup saat window ditutup"""
        self.stop_monitoring()
        if self.scrcpy_process and self.scrcpy_process.poll() is None:
            self.scrcpy_process.terminate()
        self.root.destroy()

    def run(self):
        """Menjalankan aplikasi"""
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.on_closing()

if __name__ == "__main__":
    print("🚀 Starting Android API Testing Tool v2.0...")
    print("Pastikan Anda sudah menginstall 'mitmproxy' (`pip install mitmproxy`).")
    print("‼️  PETUNJUK PENTING:")
    print("1. Hubungkan PC dan Android ke jaringan WiFi yang sama.")
    print("2. Atur proxy di WiFi Android Anda ke alamat IP PC ini dengan port 8080.")
    print("3. Di browser Android, buka 'http://mitm.it' untuk menginstall sertifikat `mitmproxy`.")
    print("4. Klik 'Start API Monitoring' untuk memulai.")

    app = AndroidAPITester()
    app.run()
