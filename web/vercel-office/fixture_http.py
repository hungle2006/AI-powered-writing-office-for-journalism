"""Shared HTTP contract for the two synthetic demo endpoints."""
from http.server import BaseHTTPRequestHandler
import json
from fixture_workflow import execute


class FixtureHandler(BaseHTTPRequestHandler):
    approval = False

    def do_POST(self):
        status = 200
        try:
            origin = self.headers.get("Origin")
            host = self.headers.get("Host", "")
            if origin and origin != "https://" + host:
                raise ValueError("Origin not allowed")
            if self.headers.get_all("Transfer-Encoding", []):
                raise ValueError("Transfer-Encoding not allowed")
            if self.headers.get_content_type() != "application/json":
                raise ValueError("JSON required")
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
                raise ValueError("Invalid Content-Length")
            n = int(lengths[0])
            if not 0 < n <= 1024:
                raise ValueError("Invalid body")
            body = json.loads(self.rfile.read(n))
            if not isinstance(body, dict):
                raise ValueError("Invalid JSON")
            if self.approval:
                if set(body) != {"approved"} or type(body["approved"]) is not bool:
                    raise ValueError("Boolean approval required")
                result = execute(body["approved"])
            else:
                if body:
                    raise ValueError("Only fixed sample supported")
                result = execute()
        except (ValueError, TypeError):
            status, result = 400, {"error": "Invalid demo request"}
        except Exception:
            status, result = 500, {"error": "Fixture workflow failed"}
        payload = json.dumps(result).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
