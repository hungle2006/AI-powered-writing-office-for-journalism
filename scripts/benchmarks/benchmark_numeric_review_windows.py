"""Compare complete deterministic review reports and local wall time."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch

from _web_root import add_web_root

add_web_root()

import scientific_review as review


def load_baseline(path):
    spec = importlib.util.spec_from_file_location("baseline_numeric_context", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.explicit_context


def fixture(labelled):
    rows = []
    for number in range(140):
        start = ("Population: adults, sample size: 80, " if number % 3 == 0
                 else "Đối tượng: trẻ em, mẫu số: 88, ") if labelled else ""
        rows.append(f"{start}Recorded {10 + number % 15} visits.")
    text = " ".join(rows)
    sources = [(f"S{i}", f"Fixture {i}", text) for i in range(1, 13)]
    draft = "\n".join(f"Population: adults, recorded {10 + i % 15} visits [S1] [S5] [S12]."
                      for i in range(24))
    return draft, sources


def run(baseline, rounds, labelled):
    data = fixture(labelled)
    candidate = review.explicit_context
    times = [[], []]
    golden = None
    for i in range(rounds + 3):
        for lane in (range(2) if i % 2 == 0 else (1, 0)):
            measure = baseline if lane == 0 else candidate
            with patch.object(review, "explicit_context", measure):
                start = perf_counter_ns()
                actual = review.review_with_claims(*data)
                elapsed = perf_counter_ns() - start
            encoded = json.dumps(actual, ensure_ascii=False, separators=(",", ":"))
            if golden is None:
                golden = encoded
            if encoded != golden:
                raise AssertionError("Review changed, including output order or provenance")
            if i >= 3:
                times[lane].append(elapsed / 1_000_000)

    def summary(samples):
        ordered = sorted(samples)
        return [round(median(ordered), 3), round(ordered[math.ceil(len(ordered) * 0.95) - 1], 3)]

    return {"labelled_sources": labelled, "source_characters_each": len(data[1][0][2]),
            "paired_runs": rounds, "byte_equal": True,
            "baseline_p50_p95_ms": summary(times[0]), "candidate_p50_p95_ms": summary(times[1])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("--rounds", type=int, default=40)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive")
    old = load_baseline(args.baseline)
    for scenario in (False, True):
        print(json.dumps(run(old, args.rounds, scenario)))
