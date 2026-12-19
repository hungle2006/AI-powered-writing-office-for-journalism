"""Run a fixed embedded-text PDF through a sealed local Docker job."""

import json
import subprocess
import sys


def fixture():
    content = b"BT /F1 12 Tf 10 50 Td (Document worker fixture) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 220 100] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
    ]
    raw = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(raw))
        raw.extend(b"%d 0 obj\n%s\nendobj\n" % (i, obj))
    xref = len(raw)
    raw.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        raw.extend(b"%010d 00000 n \n" % offset)
    raw.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref)
    return bytes(raw)


def smoke(image):
    run = ["docker", "run", "--rm", "-i", "--network", "none", "--read-only",
           "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
           "--memory", "512m", "--cpus", "1", "--pids-limit", "32", image]
    good = subprocess.run(run, input=fixture(), capture_output=True, check=True, timeout=30)
    assert json.loads(good.stdout) == [{"page": 1, "text": "Document worker fixture"}]
    for data, args in [(b"not a PDF", []), (fixture(), ["ocr"]), (b"x" * 300001, [])]:
        rejected = subprocess.run(run + args, input=data, capture_output=True, timeout=30)
        assert rejected.returncode == 2 and not rejected.stdout
    print("PASS offline non-root PDF worker: exact page, text and fail-closed controls")


if __name__ == "__main__":
    smoke(sys.argv[1])
