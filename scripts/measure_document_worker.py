"""Measure existing synthetic PDF fixtures in fresh Linux subprocesses."""

import argparse
import json
import platform
import resource
import statistics
import subprocess
import sys
from pathlib import Path

OFFICE = Path(__file__).resolve().parents[1] / "web" / "vercel-office"
CASES = {
    "pdf_text": "test_real_small_pdf_worker",
    "ocr_vietnamese_four_page_batch": "test_image_only_vietnamese_pdf_ocr",
}
# The isolated observer has only one child, so ru_maxrss is not a stale max
# from a different fixture. Linux reports KiB; this is not container memory.
OBSERVE = """
import json, resource, subprocess, sys, time
start = time.monotonic()
subprocess.run([sys.executable, '-B', '-m', 'unittest', '-q', sys.argv[1]],
               check=True, stdout=sys.stderr, timeout=90)
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
print(json.dumps({'wall_s':time.monotonic()-start, 'peak_rss_kib':usage.ru_maxrss,
                  'cpu_s':usage.ru_utime+usage.ru_stime}))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, choices=range(1, 11), default=3)
    args = parser.parse_args()
    if sys.platform != "linux":
        parser.error("Linux required for consistent ru_maxrss units")
    measures = {}
    for mode, case in CASES.items():
        test = "test_scientific_runtime.ScientificRuntimeTests." + case
        samples = [
            json.loads(subprocess.check_output(
                [sys.executable, "-B", "-c", OBSERVE, test], cwd=OFFICE, timeout=95,
            )) for _ in range(args.repeats)
        ]
        measures[mode] = {
            "samples": samples,
            "median_wall_seconds": round(statistics.median(s["wall_s"] for s in samples), 4),
            "maximum_fixture_process_rss_kib": max(s["peak_rss_kib"] for s in samples),
        }
    print(json.dumps({
        "schema": "office.document-worker-fixture-capacity.v1",
        "scope": "local_synthetic_fixtures_no_provider",
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "modes": measures,
    }, indent=2))


if __name__ == "__main__":
    main()
