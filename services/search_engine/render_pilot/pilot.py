"""Private-token arXiv discovery prototype. No model, logs, documents or corpus."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.parse import urlencode, urlsplit
import hmac
import json
import os
import re
import secrets
import signal
import subprocess
import threading
import time

LOCAL = "http://127.0.0.1:8888"
MAX_REPLY = 512000
ARTICLE = re.compile(r"/abs/(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+(?:\.[A-Za-z]{2})?/[0-9]{7})(?:v[1-9][0-9]*)?")
TOKEN = re.compile(r"[0-9a-f]{64}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def clean_candidates(rows):
    if not isinstance(rows, list):
        raise ValueError("invalid result list")
    out, seen = [], set()
    for row in rows[:30]:
        if not isinstance(row, dict):
            continue
        url, title = row.get("url"), row.get("title")
        if not isinstance(url, str) or not isinstance(title, str) or len(url) > 300:
            continue
        parts = urlsplit(url)
        if parts.netloc not in ("arxiv.org", "www.arxiv.org") or parts.scheme not in ("http", "https") or not ARTICLE.fullmatch(parts.path):
            continue
        canonical = "https://arxiv.org" + parts.path
        title = " ".join(title.split())[:300]
        if title and canonical not in seen:
            seen.add(canonical)
            out.append({"title": title, "url": canonical})
            if len(out) == 5:
                break
    return out


def read_index(query):
    params = urlencode({"q": query, "format": "json", "engines": "arxiv", "safesearch": 1})
    opener = build_opener(ProxyHandler({}), NoRedirect())
    req = Request(LOCAL + "/search?" + params, headers={"Accept": "application/json"})
    with opener.open(req, timeout=12) as response:
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise ValueError("invalid response")
        raw = response.read(MAX_REPLY + 1)
    if len(raw) > MAX_REPLY:
        raise ValueError("response limit")
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("unresponsive_engines"):
        raise ValueError("source unavailable")
    return clean_candidates(data.get("results"))


def make_handler(secret, ready, search=read_index, *, clock=time.monotonic):
    if not TOKEN.fullmatch(secret):
        raise ValueError("set a 32-byte hex bearer secret")
    expected = ("Bearer " + secret).encode("ascii")
    lock, next_allowed = threading.Lock(), float("-inf")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def reply(self, status, result):
            raw = json.dumps(result, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Connection", "close")
            if status == 429:
                self.send_header("Retry-After", "15")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/healthz":
                status = ready()
                return self.reply(200 if status else 503, {"ready": status})
            return self.reply(404, {"error": "not_found"})

        def do_POST(self):
            nonlocal next_allowed
            if self.path != "/v1/discovery":
                return self.reply(404, {"error": "not_found"})
            auth = self.headers.get_all("Authorization", [])
            if len(auth) != 1 or not hmac.compare_digest(auth[0].encode("latin-1"), expected):
                return self.reply(401, {"error": "unauthorized"})
            sizes = self.headers.get_all("Content-Length", [])
            if (self.headers.get("Transfer-Encoding") or self.headers.get_content_type() != "application/json"
                    or len(sizes) != 1 or not re.fullmatch(r"[1-9][0-9]{0,3}", sizes[0])
                    or int(sizes[0]) > 1024):
                return self.reply(400, {"error": "invalid_request"})
            try:
                payload = json.loads(self.rfile.read(int(sizes[0])))
                if not isinstance(payload, dict) or set(payload) != {"query"}:
                    raise ValueError()
                query = payload["query"]
                if (not isinstance(query, str) or not 1 <= len(query) <= 180 or query != query.strip()
                        or re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", query)):
                    raise ValueError()
            except (ValueError, OSError, UnicodeError, RecursionError):
                return self.reply(400, {"error": "invalid_request"})
            if not ready():
                return self.reply(503, {"error": "not_ready"})
            if not lock.acquire(blocking=False):
                return self.reply(429, {"error": "rate_limit"})
            try:
                now = clock()
                if now < next_allowed:
                    return self.reply(429, {"error": "rate_limit"})
                next_allowed = now + 15
                try:
                    rows = search(query)
                except (OSError, ValueError, KeyError, RecursionError):
                    return self.reply(502, {"error": "source_unavailable"})
                return self.reply(200, {"schema": "office.render-searxng-pilot.v1", "engine": "arxiv",
                                        "verification": "discovery_only_not_evidence", "results": rows})
            finally:
                lock.release()

    return Handler


class BoundedServer(ThreadingHTTPServer):
    slots = threading.BoundedSemaphore(8)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


def main():
    secret = os.environ.pop("OFFICE_PILOT_TOKEN", "")
    if not TOKEN.fullmatch(secret):
        raise SystemExit("Missing or invalid OFFICE_PILOT_TOKEN")
    env = dict(os.environ, SEARXNG_SECRET=secrets.token_hex(32),
               SEARXNG_BIND_ADDRESS="127.0.0.1", SEARXNG_PORT="8888",
               GRANIAN_ADDRESS="127.0.0.1", GRANIAN_PORT="8888", GRANIAN_WORKERS="1")
    core = subprocess.Popen(["/usr/local/searxng/entrypoint.sh"], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def ready():
        if core.poll() is not None:
            return False
        try:
            with build_opener(ProxyHandler({}), NoRedirect()).open(LOCAL + "/", timeout=1) as response:
                return response.status == 200
        except OSError:
            return False

    def stop(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    try:
        with BoundedServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), make_handler(secret, ready)) as server:
            server.serve_forever()
    finally:
        core.terminate()
        try:
            core.wait(timeout=5)
        except subprocess.TimeoutExpired:
            core.kill()
            core.wait()


if __name__ == "__main__":
    main()
