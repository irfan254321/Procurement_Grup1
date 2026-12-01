"""HTTP transport only: buffering, response headers, and exclusive listeners.

No application state, authorization, or business decisions belong here.
"""
import json
import socket
import sqlite3
from http.server import ThreadingHTTPServer


class HTTPResponseMixin:
    timeout = 10

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except sqlite3.OperationalError as error:
            if 'locked' not in str(error).lower() and 'busy' not in str(error).lower():
                raise
            self.send_data({'error': 'Server sedang sibuk. Coba kembali.'}, status=503)

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'SAMEORIGIN')
        self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
        super().end_headers()

    def send_data(self, body, mime="application/json", status=200):
        if mime == "application/json":
            body = json.dumps(body,ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        if status == 429:
            self.send_header('Retry-After', '60')
        if status == 405:
            self.send_header('Allow', 'GET, HEAD, POST, OPTIONS')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def unsupported_method(self):
        self.send_response(405)
        self.send_header('Allow', 'GET, HEAD, POST, OPTIONS')
        self.send_header('Content-Length', '0')
        self.end_headers()

    do_PUT = do_DELETE = do_PATCH = unsupported_method

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Allow', 'GET, HEAD, POST, OPTIONS')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def redirect_site(self, target):
        self.send_response(302)
        self.send_header("Location", target)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

class ExclusiveHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = False
    allow_reuse_port = False
    request_queue_size = 64

    def server_bind(self):
        if hasattr(socket,"SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

def buffer_request_body(handler, limit):
    # Never hold a database transaction while waiting for a network body.
    try:
        length = int(handler.headers.get('Content-Length', 0))
        if handler.headers.get('Transfer-Encoding') or not 0 <= length <= limit:
            raise ValueError('Ukuran permintaan tidak valid.')
        handler._request_body = handler.rfile.read(length) if length else b''
        if len(handler._request_body) != length:
            raise ValueError('Data permintaan belum lengkap.')
    except (ValueError, TimeoutError):
        handler.close_connection = True
        handler.send_data({'error': 'Data permintaan tidak lengkap atau tidak valid.'}, status=400)
        return False
    return True


def read_json_body(handler, invalid_length, limit):
    length = int(handler.headers.get("Content-Length", 0))
    if not 0 < length <= limit:
        raise ValueError(invalid_length)
    return json.loads(handler._request_body if hasattr(handler, '_request_body') else handler.rfile.read(length))

