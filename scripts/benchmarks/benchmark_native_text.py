"""Developer-only Python/C comparison; no compiler or native library at runtime."""
import ctypes
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
extractor = import_module("services.search_engine.extract")


def reference(text):
    return " ".join("".join(c for c in text if ord(c) >= 32 or c in "\n\t").split())


def compare(variants, raw, media, repeats=9):
    def call(fn):
        with patch.object(extractor, "clean", fn):
            return extractor.extract("https://example.org/", media, raw)
    results = [call(fn) for _, fn in variants]
    assert all(value == results[0] for value in results), "Extraction receipt mismatch"
    measurements = {name: [] for name, _ in variants}
    for turn in range(repeats):
        for name, fn in (variants if turn % 2 == 0 else reversed(variants)):
            start = time.perf_counter_ns()
            call(fn)
            measurements[name].append((time.perf_counter_ns() - start) / 1e6)
    return {name: round(statistics.median(values), 3) for name, values in measurements.items()}


def main():
    compiler = shutil.which("cc")
    if not compiler or not sys.platform.startswith("linux"):
        raise SystemExit("This optional experiment requires a Linux C compiler.")
    with tempfile.TemporaryDirectory() as tmp:
        library = Path(tmp) / "kernel.so"
        subprocess.run([compiler, "-O3", "-shared", "-fPIC", str(Path(__file__).with_name(
            "native_text_control.c")), "-o", str(library)], check=True)
        native = ctypes.CDLL(str(library)).office_filter_controls
        native.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p]
        native.restype = ctypes.c_size_t

        def c_filter(text):
            data = text.encode("utf-8", "surrogatepass")
            output = ctypes.create_string_buffer(len(data))
            count = native(data, len(data), output)
            return " ".join(output.raw[:count].decode("utf-8", "surrogatepass").split())

        rng = random.Random(973)
        for _ in range(1000):
            text = "".join(chr(rng.randrange(0x110000)) for _ in range(rng.randrange(250)))
            text += "\0\r\n\t\x1f \x7f"
            assert reference(text) == extractor.clean(text) == c_filter(text)
        variants = [("Python loop", reference), ("native regex", extractor.clean), ("custom C + FFI", c_filter)]
        for language, text in (("ASCII", "Public source 1234\t monthly data \rword\0value "),
                               ("Vietnamese", "Tổng số địa phương 1234\t dữ liệu 日本語 😀\rword\0value ")):
            structured = ("<article><p>" + text + "</p><a href='/ref'>Cite</a></article>") * 14000
            for size in (4000, 100000, 950000):
                raw = structured.encode()[:size]
                print(language, "HTML", len(raw), compare(variants, raw, "text/html"))
            raw = (text * 30000).encode()[:950000]
            print(language, "dense text", len(raw), compare(variants, raw, "text/plain"))
        print("Exact Unicode and full extraction parity passed; no runtime changes.")


if __name__ == "__main__":
    main()
