import hashlib
import unittest

from evaluate_numeric_review import evaluate
from scientific_review import number_anchors, numeric_trace, review_with_claims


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

    def test_exponent_receipts_keep_complete_value_and_comparator(self):
        for draft_number, source_number, qualifier in [
            ("p < 1e-6", "p = 1e-6", {"quantity": "p_value", "comparator": "<"}),
            ("p hiệu chỉnh ≤ .5E−3", "adjusted p > .5E−3",
             {"quantity": "adjusted_p_value", "comparator": "≤"}),
        ]:
            with self.subTest(draft_number=draft_number):
                draft = "🙂 Kết quả " + draft_number + " [S1]."
                source = "Biên bản: " + source_number + "."
                value = draft_number.split()[-1]
                row, = numeric_trace(draft, [("S1", "", source)])["items"]
                self.assertEqual(row["value"], value)
                self.assertEqual(row["status"], "numeric_context_requires_review")
                self.assertEqual(row["context_warnings"], ["different_statistical_comparator"])
                self.assertEqual(row["statistical_qualifier"], qualifier)
                self.assertEqual(draft[row["column_start"]:row["column_end"]], value)
                hit, = row["matches"]
                self.assertEqual(source[hit["value_start"]:hit["value_end"]], value)
                self.assertEqual(hit["text"], source[hit["start"]:hit["end"]])
                self.assertEqual(hit["source_sha256"], hashlib.sha256(source.encode()).hexdigest())

    def test_exponent_does_not_use_a_different_value_or_fragment_as_evidence(self):
        for source in ["Sample contained 6 participants.", "p = 1e-60.",
                       "p = 1E-6.", "p = 1e-6.5."]:
            with self.subTest(source=source):
                row, = numeric_trace("p = 1e-6 [S1].", [("S1", "", source)])["items"]
                self.assertEqual(row["value"], "1e-6")
                self.assertEqual(row["status"], "not_found_in_cited_excerpts")
                self.assertEqual(row["matches"], [])
        self.assertEqual(list(number_anchors("p = 1e-6.5 or 1e-6suffix.")), [])
        row, = numeric_trace("Sai số là −.5E+2% [S1].", [("S1", "", "Sai số là −.5E+2%")])["items"]
        self.assertEqual((row["value"], row["status"]), ("−.5E+2%", "literal_match"))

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

    def test_local_window_does_not_turn_a_suffix_into_end_of_text(self):
        from scientific_numeric_context import explicit_context

        for label, suffix, expected in [
            ("sample size: 120", ".5", (None, None, None)),
            ("sample size: 120", ",5", (None, None, None)),
            ("denominator: 120", "/200", (None, None, None)),
            ("denominator: 120", "0", (None, None, None)),
            ("sample size: 120", "–150", (None, None, None)),
            ("sample size: 120", " " * 100 + "to 150", (None, None, None)),
            ("denominator: 120", "\t− 150", (None, None, None)),
            ("denominator: 120", " ± .5", (None, None, None)),
            ("denominator: 120", " đến 150", (None, None, None)),
            ("denominator: 120", " — en passant", (None, None, "120")),
            ("sample size: 120", " participants", (None, "120", None)),
            ("population: adults", " " * 200 + "aged 18 to 25", (None, None, None)),
            ("population: adults", " " * 200 + ";", ("adults", None, None)),
            ("Study population: adults", "\t" * 200, ("adults", None, None)),
            ("sample size: 120", ".", (None, "120", None)),
            ("denominator: 120", " ", (None, None, "120")),
        ]:
            with self.subTest(label=label, suffix=suffix[:4]):
                prefix = "20% " + label
                self.assertEqual(explicit_context(prefix + suffix, 0, len(prefix), 0, 3), expected)

    def test_range_or_uncertainty_cannot_create_an_exact_count(self):
        cases = [
            ("n=120–150", "n=150", "nearby_sample_size", None, "150"),
            ("n=120", "n=140 to 150", "nearby_sample_size", "120", None),
            ("sample size: 120 - 150", "sample size: 150", "nearby_sample_size", None, "150"),
            ("mẫu số: 120", "mẫu số: 150 ± 10", "nearby_denominator", "120", None),
            ("mẫu số: 120 đến 150", "mẫu số: 150", "nearby_denominator", None, "150"),
        ]
        for claim_cue, source_cue, field, expected_claim, expected_source in cases:
            with self.subTest(claim_cue=claim_cue, source_cue=source_cue):
                draft = claim_cue + ", response 20% [S1]."
                source = source_cue + ", response 20%."
                index = 1 if field == "nearby_sample_size" else 2
                for text, expected in ((draft, expected_claim), (source, expected_source)):
                    anchor = next(anchor for value, anchor in number_anchors(text) if value == "20%")
                    self.assertEqual(anchor[-1][index], expected)
                trace = numeric_trace(draft, [("S1", "", source)])
                row = next(item for item in trace["items"] if item["value"] == "20%")
                witness, = row["matches"]
                self.assertEqual(row.get("context_warnings", []), [])
                self.assertEqual(trace["status"], "manual_review_required")
                self.assertEqual(witness["text"], source[witness["start"]:witness["end"]])
                self.assertEqual(witness["source_sha256"], hashlib.sha256(source.encode()).hexdigest())

    def test_formatted_count_prefix_is_not_an_exact_context_cue(self):
        from scientific_numeric_context import explicit_context
        for label in ("sample size: 1", "mẫu số: 1"):
            for suffix in (" 000", "\u00a0000", "\u202f000", "\u2009000", "'000", "’000",
                           " / 200", "\u202f⁄\u202f200", " / .5", "%", "\u00a0‰"):
                with self.subTest(label=label, suffix=suffix):
                    prefix = "20% " + label
                    self.assertEqual(explicit_context(prefix + suffix, 0, len(prefix), 0, 3),
                                     (None, None, None))

    def test_formatted_counts_do_not_manufacture_a_false_mismatch(self):
        cases = (("Cỡ mẫu: 1\u202f000", "Cỡ mẫu: 1000", "nearby_sample_size"),
                 ("mẫu số: 1 / 200", "mẫu số: 200", "nearby_denominator"))
        for ambiguous, plain, key in cases:
            for claim, source in ((ambiguous, plain), (plain, ambiguous)):
                with self.subTest(claim=claim, source=source):
                    draft = claim + ", tỷ lệ 20% [S1]."
                    source += ", tỷ lệ 20%."
                    row = next(x for x in numeric_trace(draft, [("S1", "Fixture", source)])["items"]
                               if x["value"] == "20%")
                    match, = row["matches"]
                    self.assertNotIn(key, row if claim == ambiguous else match)
                    self.assertNotIn("different_explicit_" + key.removeprefix("nearby_"),
                                     row.get("context_warnings", []))
                    self.assertEqual(row["status"], "literal_match")
                    self.assertEqual(match["text"], source[match["start"]:match["end"]])
                    self.assertEqual(match["source_sha256"], hashlib.sha256(source.encode()).hexdigest())

    def test_only_the_exact_count_can_extend_its_witness(self):
        from scientific_numeric_context import witness_bounds
        misleading = "sample size: 120–150"
        text = misleading + " " * 28 + "sample size: 120; response 20%"
        target = text.index("20%")
        start, end = witness_bounds(text, target, target + 3, (None, "120", None))
        self.assertNotIn(misleading, text[start:end])
        self.assertIn("sample size: 120; response 20%", text[start:end])

    def test_windows_match_full_suffix_reference(self):
        from random import Random
        import scientific_numeric_context as context
        families = ((context.POPULATION, context.POPULATION_BY_FORM),
                    (context.SAMPLE_SIZE, None), (context.DENOMINATOR, None))
        tokens = ("study population: women", "population: women and girls", "đối tượng: trẻ em",
                  "cỡ mẫu: 72", "sample size: 6", "n=32", "Mẫu số: 36", "denominator=10",
                  "years", "  ", "\t" * 100, ".", ";", "\r\n", "/25", ",99", ".099", "0", "é", "n=1\u202f000", "n=1 / 200", "mẫu số: 10 ‰")
        rng = Random(412)
        for _ in range(160):
            text = "20% " + " ".join(rng.choices(tokens, k=9))
            for _ in range(20):
                left = rng.randrange(len(text))
                right = rng.randrange(left, len(text) + 1)
                lo = rng.randrange(left, right + 1)
                hi = rng.randrange(lo, right + 1)
                expected = []
                for pattern, vocabulary in families:
                    values = set()
                    for item in pattern.finditer(text, left):
                        if item.start() >= right:
                            break
                        a, b = item.span(1)
                        if item.end() <= right and not (a < hi and lo < b):
                            # Full-suffix reference: no bounded regex endpos.
                            value = context._cue_value(text, item, population=vocabulary is not None)
                            if value is not None:
                                values.add(value)
                    expected.append(next(iter(values)) if len(values) == 1 else None)
                self.assertEqual(context.explicit_context(text, left, right, lo, hi), tuple(expected))


if __name__ == "__main__":
    unittest.main()
