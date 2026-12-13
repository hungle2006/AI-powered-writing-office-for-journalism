"""Measure lexical retrieval against a small, manually labeled fixture.

Synthetic examples only. No network, private projects, provider, or persistence.
Relevant means a complete expected excerpt from the designated source.
"""
import hashlib
import json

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


def evaluate():
    rows = []
    for label, query, answer, distractor in CASES:
        sources = [
            ("N1", "Ghi chú", distractor),
            ("N2", "Bản mục lục", "Danh sách nguồn và phương pháp biên tập."),
        ]
        if answer is not None:
            sources.append(("G1", "Bảng kết quả", answer))
        originals = {source_id: body for source_id, _, body in sources}
        hits = retrieve_passages(sources, query)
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


def main():
    rows = evaluate()
    print(json.dumps({
        "cases": rows,
        "at_1": summarize(rows, 1),
        "at_3": summarize(rows, 3),
        "unanswerable_with_hits": sum(not row["answerable"] and bool(row["relevant"]) for row in rows),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
