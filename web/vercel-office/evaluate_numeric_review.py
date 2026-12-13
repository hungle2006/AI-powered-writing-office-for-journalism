"""Evaluate fixed lexical warning gold labels; never a scientific verifier."""
import hashlib
import json
from pathlib import Path

from scientific_review import numeric_trace

GOLD = Path(__file__).with_name("testdata") / "numeric_context_gold.json"


def evaluate(path=GOLD):
    raw = Path(path).read_bytes()
    dataset = json.loads(raw)
    tp = fp = fn = tn = 0
    incorrect, groups = [], {}
    for case in dataset["cases"]:
        report = numeric_trace(case["draft"], [("S1", "Authored fixture", case["source"])])
        rows = [row for row in report["items"] if row["value"] == case["target"]]
        if len(rows) != 1:
            raise ValueError(f"Gold target must have one result: {case['id']}")
        actual = sorted(rows[0].get("context_warnings", []))
        expected = sorted(case["warnings"])
        pred, gold = bool(actual), bool(expected)
        tp += pred and gold
        fp += pred and not gold
        fn += not pred and gold
        tn += not pred and not gold
        group = groups.setdefault(case["group"], {"cases": 0, "exact_warning_sets": 0})
        group["cases"] += 1
        group["exact_warning_sets"] += actual == expected
        if actual != expected:
            incorrect.append({"id": case["id"], "expected": expected, "actual": actual})
    return {"schema": "office.numeric-review-evaluation.v1",
            "dataset_sha256": hashlib.sha256(raw).hexdigest(), "cases": len(dataset["cases"]),
            "true_positives": tp, "false_positives": fp, "false_negatives": fn, "true_negatives": tn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "exact_warning_sets": len(dataset["cases"]) - len(incorrect),
            "groups": groups, "incorrect": incorrect,
            "provenance": dataset["provenance"],
            "limitation": "Binary metrics measure explicit numeric-context warning presence against authored labels. "
                          "This synthetic, developer-authored set is not independently expert-annotated, representative "
                          "of research literature or evidence of semantic/factual verification accuracy. Missing cues "
                          "and implicit or ambiguous contexts intentionally yield no mismatch warning."}


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
