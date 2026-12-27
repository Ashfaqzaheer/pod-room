import json, os, signal, socket, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

START = time.time()
requests = 0

def burn(seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        pass

class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        data = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        global requests
        if self.path == "/api/info":
            requests += 1
            self.send(200, {"pod": socket.gethostname(), "node": os.getenv("NODE_NAME", "docker"),
                            "version": os.getenv("APP_VERSION", "v1"), "uptime": int(time.time() - START)})
        elif self.path == "/api/health":
            self.send(200, {"status": "alive"})
        elif self.path == "/api/ready":
            bad = os.getenv("FAIL_READY") == "true"
            self.send(503 if bad else 200, {"ready": not bad})
        elif self.path == "/metrics":
            self.send(200, f"app_requests_total {requests}\n", "text/plain")
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/api/load":
            threading.Thread(target=burn, daemon=True).start()
            self.send(200, {"pod": socket.gethostname()})
        elif self.path == "/api/crash":
            self.send(200, {"pod": socket.gethostname()})
            threading.Timer(0.5, os._exit, args=[1]).start()
        else:
            self.send(404, {"error": "not found"})

    def log_message(self, *args):
        pass

signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
ThreadingHTTPServer(("0.0.0.0", 5000), Handler).serve_forever()
