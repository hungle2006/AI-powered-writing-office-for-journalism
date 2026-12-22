"""Compare deterministic local retrieval with a supplied pre-change module."""
import argparse
import importlib.util
from pathlib import Path
import random
import statistics
import time
import tracemalloc

from _web_root import add_web_root

add_web_root()

from scientific_knowledge import retrieve_passages

VARIANTS = (
    "Điều tra dân số tại Đà Nẵng", "population labour and research", " tuổi thọ năm 2024",
    "văn hóa kinh tế giáo dục", "Nghiên cứu chất lượng dữ liệu", "x" * 502, "    ", "한 글",
)
QUERIES = ("dan so", "dieu tra", "labor", "văn hoá nghiên cứu", "dữ liệu", "", ".", "2024 research", "missing")


def baseline(path):
    spec = importlib.util.spec_from_file_location("baseline_knowledge", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.retrieve_passages


def check_equivalence(before):
    rng = random.Random(714)
    for case in range(140):
        sources = [
            (f"S{i}", rng.choice(VARIANTS), "\n".join(rng.choices(VARIANTS, k=rng.randrange(40))))
            for i in range(rng.randrange(1, 10))
        ]
        query = rng.choice(QUERIES)
        if retrieve_passages(iter(sources), query) != before(iter(sources), query):
            raise AssertionError(f"Output mismatch in case {case}")
    print("140 paired output comparisons exact")


def benchmark(before):
    functions = [before, retrieve_passages]
    for label, frequent in [("sparse", False), ("dense", True)]:
        sources = [
            (f"S{i}", "Dân số", "\n".join(
                (VARIANTS[0] if frequent or (i + j) % 50 == 0 else VARIANTS[3]) + " chỉ số khảo sát dài " * 4
                for j in range(42)
            ))
            for i in range(12)
        ]
        samples = [[], []]
        for n in range(60):
            for i in (1, 0) if n % 2 else (0, 1):
                start = time.perf_counter_ns()
                functions[i](sources, "dân số")
                samples[i].append((time.perf_counter_ns() - start) / 1e6)
        for name, function, sample in zip(("before", "after"), functions, samples):
            tracemalloc.start()
            function(sources, "dân số")
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            print(f"{label:6} {name:6} P50 {statistics.median(sample):.3f} ms, "
                  f"P95 {sorted(sample)[56]:.3f} ms, peak Python allocations {peak:,} B")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    before = baseline(args.baseline)
    check_equivalence(before)
    benchmark(before)


if __name__ == "__main__":
    main()
