"""HTTP front end. Run:  python3 server.py   (PORT and HOST environment variables are honoured)."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from alcovia_tools.errors import INVALID, NOT_FOUND
from alcovia_tools.service import call_tool, error, list_tools
from alcovia_tools.store import Store

MAX_BODY = 1_000_000


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return None, "Request body too large."
            raw = self.rfile.read(length) if length else b""
            try:
                return json.loads(raw.decode("utf-8") or "{}"), None
            except ValueError:
                return None, "Request body is not valid JSON."

        def do_GET(self):
            if self.path.rstrip("/") == "/tools":
                self._send(200, {"tools": list_tools()})
            elif self.path.rstrip("/") == "/health":
                self._send(200, {"ok": True})
            else:
                self._send(404, error(NOT_FOUND, "No such endpoint."))

        def do_POST(self):
            path = self.path.split("?")[0].rstrip("/")
            body, problem = self._read_json()
            if path == "/reset":
                with store.lock:
                    store.reset()
                self._send(200, {"ok": True, "data": {"reset": True}})
            elif path.startswith("/tools/"):
                if problem:
                    self._send(400, error(INVALID, problem))
                    return
                result = call_tool(store, path[len("/tools/"):], body)
                unknown_tool = not result["ok"] and result["error"]["message"].startswith("Unknown tool")
                self._send(404 if unknown_tool else 200, result)
            else:
                self._send(404, error(NOT_FOUND, "No such endpoint."))

        def log_message(self, fmt, *args):
            pass  # keep the console quiet

    return Handler


def main():
    host, port = os.environ.get("HOST", "0.0.0.0"), int(os.environ.get("PORT", "8000"))
    store = Store()
    server = ThreadingHTTPServer((host, port), make_handler(store))
    print("Alcovia tool service listening on http://%s:%d (now = %s)" % (host, port, store.now.isoformat()))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
