"""Single-use stdin worker for embedded PDF text; no network listener."""

import os
import sys
import sysconfig
from pathlib import Path


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit(2)
    worker = Path(__file__).with_name("scientific_pdf_worker.py")
    os.execv(sys.executable, [
        sys.executable, "-I", "-B", str(worker), "text", "1",
        sysconfig.get_path("purelib"),
    ])
