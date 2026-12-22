"""Test the existing local-only preview with a synthetic editorial request."""
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen([
        sys.executable, str(ROOT / "web/vercel-office/preview_server.py"),
        "--host", "127.0.0.1", "--port", str(port),
    ])
    try:
        for attempt in range(30):
            if server.poll() is not None:
                raise RuntimeError("Offline preview exited before becoming ready")
            try:
                with urlopen(base + "/start.html", timeout=2) as response:
                    assert response.status == 200
                    assert b"<html" in response.read().lower()
                break
            except URLError:
                if attempt == 29:
                    raise
                time.sleep(0.2)

        fixture = {
            "topic": "Synthetic Codespaces smoke test",
            "sources": [{"title": "Fixture", "text": "A synthetic source for offline editorial testing only."}],
        }
        request = Request(
            base + "/api/editorial", json.dumps(fixture).encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        assert result["mode"] == "rule_based"
        assert result["external_verification"] is False
        assert result["status"] == "awaiting_approval"
        assert len(result["notes"]) == 12
        print("Offline preview PASS: 12 deterministic steps, no live AI or cloud writes.")
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


if __name__ == "__main__":
    main()
