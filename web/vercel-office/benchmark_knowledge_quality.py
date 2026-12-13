"""Measure lexical retrieval against a small, manually labeled fixture.

Synthetic examples only. No network, private projects, provider, or persistence.
Relevant means a complete expected excerpt from the designated source.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import time

from scientific_knowledge import retrieve_passages

# Each query has one near-match distractor, one neutral source, and at most
# one labeled answer. Put the distractor first to avoid favoring tie order.
CASES = [('micrograms',
  'Đà Nẵng PM2.5 2024',
  'Đà Nẵng ghi nhận PM2.5 trung bình 18 µg/m³ năm 2024.',
  'Đà Nẵng ghi nhận PM2.5 trung bình 12 µg/m³ năm 2023.'),
 ('percent denominator',
  'xe buýt Hà Nội 2024 tỷ lệ sinh viên',
  'Tỷ lệ sinh viên Hà Nội sử dụng xe buýt là 38% năm 2024.',
  'Hà Nội ghi nhận tỷ lệ sinh viên biết tuyến xe buýt là 62% năm 2024.'),
 ('missing accent',
  'da nang dien tich cong vien 2024',
  'Diện tích công viên tại Đà Nẵng là 28 ha năm 2024.',
  'Diện tích quy hoạch công viên tại Đà Nẵng dự kiến 32 ha năm 2024.'),
 ('English time scope',
  'Downtown bus trips weekday 2024',
  'Downtown recorded 140 weekday bus trips in 2024.',
  'Downtown recorded 100 weekend bus trips in 2024.'),
 ('percent vs point',
  'bike commuting change percentage points',
  'Bike commuting increased by 3 percentage points.',
  'Bike trips increased by 3 percent; the percentage points measure was not reported.'),
 ('denominator English',
  'urban canopy household sampling',
  'The urban canopy survey used a household sampling frame and sampled 320 addresses.',
  'The urban canopy report mentions household sampling but only surveyed city-owned park '
  'parcels.'),
 ('synonym',
  'cây xanh quanh nhà',
  'Độ che phủ tán cây trong khu dân cư là 24%.',
  'Chương trình phát cây xanh quanh nhà văn hóa quận chưa có số đo diện tích.'),
 ('missing evidence',
  'mực nước sông Hàn năm 2024',
  None,
  'Báo cáo năm 2024 nêu mức chi phí đo mực nước sông Hàn, nhưng không công bố số đo.')]


# Additional authored bilingual cases, reported separately from the historical
# eight-case fixture. These are lexical labels, not claims of general semantics.
ADDITIONAL_CASES = [
    ("river names", "Nile river water level", "Nile river water level was 2 m.",
     "Han river water level was 4 m."),
    ("soil analyte", "soil mercury concentration 2024", "Soil mercury concentration was 3 mg/kg in 2024.",
     "Soil lead concentration was 3 mg/kg in 2024."),
    ("English no measurement", "river water level 2024", None,
     "River water level data for 2024 were not available."),
    ("Vietnamese no measurement", "ha noi PM2.5 2024", None,
     "Hà Nội năm 2024 chưa có số đo PM2.5."),
    ("English unavailable requested", "river level data unavailable",
     "River level data were unavailable.", "River level data were recorded at 2 m."),
    ("Vietnamese absence requested", "ha noi chua co so do",
     "Hà Nội chưa có số đo trong tài liệu.", "Hà Nội có số đo 12 m trong tài liệu."),
    ("English query Vietnamese alias", "tree canopy residential 2024",
     "Tán cây trong khu dân cư đạt 24% năm 2024.", "Tán cây trong công viên đạt 24% năm 2024."),
    ("Vietnamese query English alias", "tan cay khu dan cu 2024",
     "Residential tree canopy was 24% in 2024.", "Park tree canopy was 24% in 2024."),
    ("English functional words", "What was weekday bus ridership in 2024?",
     "Weekday bus ridership was 140 trips in 2024.", "Weekend bus ridership was 140 trips in 2024."),
    ("Vietnamese year scope", "da nang luong mua 2025",
     "Đà Nẵng ghi nhận lượng mưa 240 mm năm 2025.", "Đà Nẵng ghi nhận lượng mưa 260 mm năm 2024."),
    ("negative outcome is evidence", "treatment mortality 2025",
     "Treatment did not improve mortality in 2025: the difference was 0%.", "Treatment costs were recorded in 2025."),
    ("cost is not measurement", "water level 2025", None,
     "Water level measurement costs in 2025 were reported, but no measurement values were available."),
]


def evaluate(retriever=retrieve_passages, cases=CASES):
    rows = []
    for label, query, answer, distractor in cases:
        sources = [
            ("N1", "Ghi chú", distractor),
            ("N2", "Bản mục lục", "Danh sách nguồn và phương pháp biên tập."),
        ]
        if answer is not None:
            sources.append(("G1", "Bảng kết quả", answer))
        originals = {source_id: body for source_id, _, body in sources}
        hits = retriever(sources, query)
        relevant = []
        for hit in hits:
            original = originals[hit["source_id"]]
            if (hit["text"] != original[hit["start"]:hit["end"]]
                    or hit["source_sha256"] != hashlib.sha256(original.encode()).hexdigest()):
                raise ValueError(f"{label}: hit no longer matches source coordinates or digest")
            relevant.append(
                hit["source_id"] == "G1" and answer is not None and answer in hit["text"]
            )
        rows.append({"case": label, "answerable": answer is not None, "relevant": relevant})
    return rows


def summarize(rows, k):
    top = [row["relevant"][:k] for row in rows]
    return {
        "queries_with_full_excerpt": sum(any(found) for found in top),
        "answerable_queries": sum(row["answerable"] for row in rows),
        "relevant_passages": sum(sum(found) for found in top),
        "returned_passages": sum(len(found) for found in top),
    }


def quality_report(retriever):
    rows = evaluate(retriever)
    additional = evaluate(retriever, ADDITIONAL_CASES)
    return {
        "cases": rows,
        "at_1": summarize(rows, 1),
        "at_3": summarize(rows, 3),
        "unanswerable_with_hits": sum(not row["answerable"] and bool(row["relevant"]) for row in rows),
        "additional_at_1": summarize(additional, 1),
        "additional_at_3": summarize(additional, 3),
        "additional_unanswerable_with_hits": sum(not row["answerable"] and bool(row["relevant"])
                                                 for row in additional),
    }


def paired_latency(before, after):
    sources = [(f"S{i}", "Tree canopy", "\n".join(
        f"Residential tree canopy was {j}% in 2024. Unrelated material about local planning and observation."
        for j in range(40))) for i in range(12)]
    samples = [[], []]
    for repetition in range(40):
        for index in ((1, 0) if repetition % 2 else (0, 1)):
            start = time.perf_counter_ns()
            (before, after)[index](sources, "tree canopy residential 2024")
            samples[index].append((time.perf_counter_ns() - start) / 1e6)
    return {"scope": "synthetic local CPU fixture, not live Production latency",
            "source_characters": sum(len(text) for _, _, text in sources),
            "samples_per_version": 40,
            **{name: {"p50_ms": round(statistics.median(values), 3),
                      "p95_ms": round(sorted(values)[37], 3)}
               for name, values in zip(("before", "after"), samples)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="Reviewed baseline Python module for a paired local comparison")
    args = parser.parse_args()
    result = {"candidate": quality_report(retrieve_passages)}
    if args.baseline:
        spec = importlib.util.spec_from_file_location("knowledge_quality_baseline", args.baseline)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result["baseline"] = quality_report(module.retrieve_passages)
        result["latency"] = paired_latency(module.retrieve_passages, retrieve_passages)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
