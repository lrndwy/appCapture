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
            'content': flow.request.get_text(strict=False), # get_text() lebih aman dari .text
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
            'timestamp': flow.request.timestamp_start, # Gunakan timestamp dari flow
        }

        # Cetak sebagai satu baris JSON ke stdout
        # Gunakan encoding utf-8 untuk menangani karakter non-ASCII
        print(json.dumps(flow_log, ensure_ascii=False))
        sys.stdout.flush() # Pastikan data langsung dikirim

# Ini adalah cara standar untuk mendaftarkan addon di mitmproxy
addons = [FlowPrinter()]
