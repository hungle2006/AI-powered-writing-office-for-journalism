import unittest

from scientific_numeric_context import explicit_context
from scientific_review import review_with_claims


class CaseInsensitiveLabelTests(unittest.TestCase):
    def test_simple_case_match_without_casefold_form_is_not_a_population(self):
        # re.I treats dotless ı as i, but casefold() keeps it distinct. Such a
        # label is not an allowlisted form and must establish nothing.
        for text in ("Population: chıldren, 20 cases.", "Population: patıents, 20 cases."):
            with self.subTest(text=text):
                self.assertEqual(explicit_context(text, 0, len(text), 22, 24), (None, None, None))
                audit, trace = review_with_claims(text + " [S1]", [("S1", "", "Population: children, 20 cases.")])
                row, = trace["items"]
                self.assertEqual((row["value"], row["status"]), ("20", "literal_match"))
                audit, trace = review_with_claims("Population: children, 20 cases [S1].", [("S1", "", text)])
                self.assertEqual(trace["items"][0]["status"], "literal_match")
        # Full case folding that reaches an allowlisted form is still the same label.
        text = "Population: ſtudents, 20 cases."
        self.assertEqual(explicit_context(text, 0, len(text), 22, 24)[0], "students")


class TypographicSpaceUnitTests(unittest.TestCase):
    def status(self, draft, source):
        _, trace = review_with_claims(draft, [("S1", "", source)])
        row = trace["items"][0]
        return row["value"], row["status"], row.get("context_warnings")

    def test_thin_and_narrow_no_break_spaces_keep_the_explicit_unit(self):
        # SI/French typography separates value and unit with U+202F or U+2009.
        for gap in ("\u202f", "\u2009"):
            with self.subTest(gap=repr(gap)):
                self.assertEqual(self.status(f"Mass 5{gap}kg [S1].", "Mass 5 mg."),
                                 ("5", "numeric_context_requires_review", ["different_explicit_unit"]))
                self.assertEqual(self.status(f"Rate 12.5{gap}% [S1].", "Rate 12.5 percentage points."),
                                 ("12.5%", "numeric_context_requires_review", ["different_explicit_unit"]))
                self.assertEqual(self.status(f"Rate 12.5{gap}% [S1].", "Rate 12.5%."), ("12.5%", "literal_match", None))
                self.assertEqual(self.status("Mass 5 kg [S1].", f"Mass 5{gap}kg."), ("5", "literal_match", None))
                self.assertEqual(self.status(f"Gain 3{gap}percentage{gap}points [S1].", "Gain 3%."),
                                 ("3", "numeric_context_requires_review", ["different_explicit_unit"]))

    def test_thin_and_narrow_no_break_spaces_keep_the_statistical_comparator(self):
        for gap in ("\u202f", "\u2009"):
            with self.subTest(gap=repr(gap)):
                self.assertEqual(self.status("Effect p = 0.001 [S1].", f"Effect p{gap}<{gap}0.001."),
                                 ("0.001", "numeric_context_requires_review", ["different_statistical_comparator"]))
                self.assertEqual(self.status(f"Effect p{gap}={gap}0.001 [S1].", "Effect p < 0.001."),
                                 ("0.001", "numeric_context_requires_review", ["different_statistical_comparator"]))
                self.assertEqual(self.status(f"Effect adjusted{gap}p{gap}<{gap}.05 [S1].", "Effect p < .05."),
                                 (".05", "numeric_context_requires_review", ["different_statistical_quantity"]))
                self.assertEqual(self.status(f"Effect p{gap}<{gap}0.001 [S1].", "Effect p < 0.001."),
                                 ("0.001", "literal_match", None))


class SetextBibliographyTests(unittest.TestCase):
    def test_setext_bibliography_heading_is_not_a_body_citation(self):
        from harness_citations import citations_match
        from scientific_review import source_reference_checks

        for heading in ("References\n==========", "Tài liệu tham khảo\n---", "  Bibliography:\n=\n"):
            with self.subTest(heading=heading):
                draft = f"Measured 20 kg.\n\n{heading}\n- [S1] Fixture (2024).\n- [S9] Unknown."
                self.assertEqual(source_reference_checks(draft, ["S1"]),
                                 {"source_reference_present": False, "unknown_source_ids": ["S9"]})
                audit, trace = review_with_claims(draft, [("S1", "", "Measured 20 kg.")])
                self.assertEqual([row["line"] for row in trace["items"]], [1])
                self.assertEqual([claim["source_ids"] for claim in audit["claim_audit"]["claims"]
                                  if claim["line"] != 3], [[]])
                label = "[web-" + "a" * 24 + "-1]"
                self.assertFalse(citations_match(draft.replace("[S1]", label), frozenset({label})))

    def test_setext_heading_closes_the_bibliography(self):
        from scientific_review import source_reference_checks

        draft = "Intro.\n## References\n- [S1] Fixture.\n\nAppendix\n--------\nMeasured 20 kg [S1]."
        self.assertTrue(source_reference_checks(draft, ["S1"])["source_reference_present"])
        _, trace = review_with_claims(draft, [("S1", "", "Measured 20 kg.")])
        row, = trace["items"]
        self.assertEqual((row["line"], row["status"]), (7, "literal_match"))
        # A deeper ATX subsection stays inside a setext level-1 bibliography.
        # Like Markdown, a setext heading takes its whole paragraph as title.
        nested = "Intro.\n\nReferences\n===\n## Datasets\n- [S1] Fixture.\n# Results\nMeasured 20 kg [S1]."
        self.assertTrue(source_reference_checks(nested, ["S1"])["source_reference_present"])
        self.assertFalse(source_reference_checks(nested.rsplit("\n", 2)[0], ["S1"])["source_reference_present"])
        joined = "Measured 20 kg.\nReferences\n===\n- [S1] Fixture."
        self.assertTrue(source_reference_checks(joined, ["S1"])["source_reference_present"])


if __name__ == "__main__":
    unittest.main()
