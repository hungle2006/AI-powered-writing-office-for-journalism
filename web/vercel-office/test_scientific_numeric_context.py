import hashlib
import unittest

from evaluate_numeric_review import evaluate
from scientific_review import numeric_trace, review_with_claims


class NumericContextTests(unittest.TestCase):
    def test_fixed_bilingual_gold_warning_sets(self):
        result = evaluate()
        self.assertEqual(result["cases"], 42)
        # The preexisting conservative repeated-value policy reports one false
        # positive when an uncoded count and a percent share the same digits.
        # Keep that known limitation visible instead of relabelling the gold.
        self.assertEqual([row["id"] for row in result["incorrect"]], ["denominator-ratio-not-parsed"])
        self.assertEqual(result["exact_warning_sets"], 41)
        self.assertEqual(result["false_positives"], 1)
        self.assertEqual(result["false_negatives"], 0)
        self.assertEqual(result["precision"], 0.95)
        self.assertEqual(result["recall"], 1)

    def test_new_cues_keep_exact_source_and_claim_provenance(self):
        source = "Đối tượng: trẻ em, cỡ mẫu: 50, mẫu số: 40, tỷ lệ 20%."
        draft = "Đối tượng: phụ nữ, cỡ mẫu: 100, mẫu số: 80, tỷ lệ 20% [S1]."
        audit, trace = review_with_claims(draft, [("S1", "Fixture", source)])
        row = next(row for row in trace["items"] if row["value"] == "20%")
        self.assertEqual(row["explicit_population"], "women")
        self.assertEqual(row["nearby_sample_size"], "100")
        self.assertEqual(row["nearby_denominator"], "80")
        witness, = row["matches"]
        self.assertEqual(witness["explicit_population"], "children")
        self.assertEqual(witness["source_sha256"], hashlib.sha256(source.encode()).hexdigest())
        self.assertEqual(witness["text"], source[witness["start"]:witness["end"]])
        self.assertIn("Đối tượng: trẻ em", witness["text"])
        self.assertIn("cỡ mẫu: 50", witness["text"])
        self.assertIn("mẫu số: 40", witness["text"])
        self.assertEqual(draft[row["column_start"]:row["column_end"]], "20%")
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["verification_status"], "needs_human_review")
        self.assertIn("explicit_numeric_context_mismatch", claim["reasons"])

    def test_repeated_outcomes_do_not_hide_cohort_mismatch(self):
        source = "Population: adults, response 20%. Population: children, response 20%."
        row, = numeric_trace("Population: adults, response 20% [S1].", [("S1", "", source)])["items"]
        self.assertIn("different_explicit_population", row["context_warnings"])

    def test_sample_and_denominator_counts_do_not_compare_to_themselves(self):
        source = "n=100, denominator=80, response 20%."
        rows = numeric_trace("n=100, denominator=80, response 20% [S1].", [("S1", "", source)])["items"]
        self.assertTrue(all(row["status"] == "literal_match" for row in rows))

    def test_window_cannot_establish_population_from_partial_label(self):
        from scientific_numeric_context import explicit_context
        text = "20% " + "x" * 10 + " population: adults aged 18 to 25"
        right = text.index("adults") + len("adults")
        self.assertIsNone(explicit_context(text, 0, right, 0, 3)[0])


if __name__ == "__main__":
    unittest.main()
