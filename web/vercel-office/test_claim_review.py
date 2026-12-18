"""Hand-authored deterministic attribution gold cases, not a semantic benchmark."""
import hashlib
import unittest
from unittest.mock import patch

from scientific_claims import _digest, claim_audit
from scientific_review import SOURCE_REF, citation_clauses, number_anchors, numeric_trace, review_with_claims


class ClaimReviewTests(unittest.TestCase):
    def review(self, draft, text="Measured 20 kg."):
        audit, _ = review_with_claims(draft, [("S1", "Fixture", text)])
        return audit["claim_audit"]

    def test_numeric_trace_indexes_only_used_unambiguous_sources_once(self):
        used = "Measured exactly 20 kg and 25 kg."
        unused = "Uncited sample measured 20 kg."
        first = "Ambiguous original measured 20 kg."
        second = "Ambiguous duplicate measured 25 kg."
        sources = [("S1", "Used", used), ("S2", "Unused", unused),
                   ("S3", "Conflicting", first), ("S3", "Conflicting", second)]
        draft = "Measured 20 kg [S1].\nMeasured 25 kg [S1].\nMeasured 20 kg [S3]."
        with patch("scientific_review.number_anchors", wraps=number_anchors) as scan:
            result = numeric_trace(draft, sources)
        scanned = [call.args[0] for call in scan.call_args_list]
        self.assertEqual(scanned.count(used), 1)
        self.assertTrue({unused, first, second}.isdisjoint(scanned))
        self.assertEqual([item["status"] for item in result["items"]],
                         ["literal_match", "literal_match", "no_cited_excerpt"])
        for item in result["items"][:2]:
            witness = item["matches"][0]
            self.assertEqual(witness["source_sha256"], hashlib.sha256(used.encode()).hexdigest())
            self.assertEqual(used[witness["value_start"]:witness["value_end"]], item["value"].split()[0])

    def test_saved_excerpt_aliases_keep_full_scope_conflicts_and_precedence(self):
        from harness_citations import evidence_for_draft

        def row(eid, sid, excerpt, title='', *, selected=False):
            return {'evidence_id': eid, 'source_id': sid, 'excerpt': excerpt, 'title': title,
                    'selection': {'start': 0} if selected else None, 'source_sha256': 'a' * 64}

        items = [
            row('ev-a', 'S2', 'Same excerpt.', 'First selected', selected=True),
            row('ev-b', 'S2', 'Same excerpt.', 'Full'),
            row('ev-c', 'S3', 'Full excerpt.'),
            row('ev-d', 'S3', 'Different selected excerpt.', selected=True),
            row('ev-e', 'S1', 'A full excerpt.', 'Before S2'),
            row('ev-f', 'S4', 'Selected only.', selected=True),
            row('ev-g', 'S5', 'Indirect reference.'),
            row('S5', None, 'Exact-label evidence.', 'Direct'),
            row('ev-h', {'ignored': True}, 'No document label.'),
        ]
        with patch('scientific_factory.evidence_packet', return_value={'items': items}):
            labels, excerpts = evidence_for_draft({}, {'kind': 'model'})
        self.assertEqual(excerpts, [(r['evidence_id'], r['title'], r['excerpt']) for r in items]
                         + [('S1', 'Before S2', 'A full excerpt.'),
                            ('S2', 'Full', 'Same excerpt.')])
        self.assertEqual(labels, frozenset('[' + ident + ']' for ident, _, _ in excerpts))

    def test_document_alias_requires_same_saved_provenance_not_just_same_text(self):
        from harness_citations import evidence_for_draft, review_checkpoint

        excerpt = "Measured 20 kg."
        draft = {'kind': 'model', 'task_id': 'draft', 'input': {'deps': ['source_a', 'source_b']}}
        match = {'evidence_id': 'ev-a', 'source_id': 'S1', 'text': excerpt,
                 'source_sha256': 'a' * 64, 'start': 0, 'end': len(excerpt)}

        def node(task, row, url):
            return {'task_id': task, 'kind': 'tool', 'tool': 'evidence', 'state': 'completed',
                    'version': 1, 'result': {'scientific': {
                        'document': {'url': url, 'title': 'Example'},
                        'matches': [row],
                    }}}

        first_url = 'https://first.invalid/article'
        for changes, url, expect_alias in [
                ({}, first_url, True),
                ({'source_sha256': None}, first_url, False),
                ({}, 'https://second.invalid/article', False),
                ({'source_sha256': 'b' * 64}, first_url, False),
                ({'start': 18, 'end': 18 + len(excerpt)}, first_url, False),
        ]:
            with self.subTest(changes=changes, second_url=url):
                wf = {'project_id': 'test', 'workflow_id': 'test', 'nodes': [
                    node('source_a', match, first_url),
                    node('source_b', {**match, 'evidence_id': 'ev-b', **changes}, url),
                ]}
                labels, excerpts = evidence_for_draft(wf, draft)
                self.assertTrue({'[ev-a]', '[ev-b]'} <= labels)
                self.assertEqual('[S1]' in labels, expect_alias)
                audit, trace, checks = review_checkpoint('Measured 20 kg [S1].', labels, excerpts)
                claim, = audit['claim_audit']['claims']
                self.assertEqual(claim['verification_status'],
                                 'supported' if expect_alias else 'unverifiable')
                self.assertEqual(checks['source_reference_present'], expect_alias)
                self.assertEqual(trace['items'][0]['status'],
                                 'literal_match' if expect_alias else 'no_cited_excerpt')
                if not expect_alias:
                    exact, _, _ = review_checkpoint('Measured 20 kg [ev-b].', labels, excerpts)
                    self.assertEqual(exact['claim_audit']['claims'][0]['verification_status'], 'supported')

    def test_gold_attribution_and_review_boundaries(self):
        # Expected statuses are manually assigned for these controlled excerpts.
        # The metric concerns safety review flags only, not scientific truth.
        cases = [
            ("Measured 20 kg [S1].", "Measured 20 kg.", "supported"),
            ("  Measured   20 kg [S1].", "Measured 20 kg.", "supported"),
            ("Measured 20 kg [S1].", "Measured 20 people.", "needs_human_review"),
            ("Measured 20 kg [S1].", "Different measure 20 kg.", "needs_human_review"),
            ("Measured 21 kg [S1].", "Measured 20 kg.", "needs_human_review"),
            ("Measured 20 kg [S9].", "Measured 20 kg.", "unverifiable"),
            ("Measured 20 kg [S1].", "", "unverifiable"),
            ("Measured 20 kg.", "Measured 20 kg.", "unsupported"),
            ("AI caused better scores [S1].", "AI was associated with better scores.", "needs_human_review"),
            ("AI improved scores [S1].", "AI did not improve scores.", "needs_human_review"),
            ("AI improved scores [S1].", "Possible evidence: AI improved scores.", "needs_human_review"),
            ("p > 0.05 [S1].", "p <= 0.05.", "needs_human_review"),
            ("20% [S1].", "20 percentage points.", "needs_human_review"),
            ("DOI verifies this claim [S1].", "DOI: 10.1234/fixture.", "needs_human_review"),
        ]
        tp = fp = fn = 0
        for draft, source, expected in cases:
            with self.subTest(draft=draft, source=source):
                claim, = self.review(draft, source)["claims"]
                self.assertEqual(claim["verification_status"], expected)
                self.assertEqual(claim["review_status"], "pending_human_review")
                flag = claim["verification_status"] != "supported"
                gold = expected != "supported"
                tp += flag and gold
                fp += flag and not gold
                fn += not flag and gold
        self.assertEqual((tp, fp, fn), (12, 0, 0))

    def test_grouped_project_citations_preserve_local_claims_and_evidence(self):
        first = "Measured 20 kg."
        second = "Measured 20 people."
        draft = "1. 🙂 Measured 20 kg. [S1; S2, S1] Another sample had 8 people."
        audit, trace = review_with_claims(draft, [("S1", "Weight", first),
                                                  ("S2", "People", second)])
        claim, uncited = audit["claim_audit"]["claims"]
        number, later = trace["items"]
        self.assertEqual(claim["source_ids"], ["S1", "S2"])
        self.assertEqual(claim["verification_status"], "needs_human_review")
        self.assertEqual(uncited["source_ids"], [])
        self.assertEqual(later["status"], "no_cited_excerpt")
        self.assertEqual(number["context_warnings"], ["different_explicit_unit"])
        self.assertEqual(draft[number["column_start"]:number["column_end"]], "20")
        originals = {"S1": first, "S2": second}
        self.assertEqual({hit["source_id"] for hit in claim["exact_excerpts"]}, set(originals))
        for hit in claim["exact_excerpts"]:
            text = originals[hit["source_id"]]
            self.assertEqual(hit["text"], text[hit["start"]:hit["end"]])
            self.assertEqual(hit["source_sha256"], hashlib.sha256(text.encode()).hexdigest())
        self.assertEqual(audit["warnings"], [
            {"line": 1, "reasons": ["numeric_clause_without_source_id"]}])

    def test_grouped_harness_citations_never_hide_unknown_evidence(self):
        from harness_citations import citations_match, review_draft
        scoped = "ev-" + "a" * 64
        labels = frozenset({"[" + scoped + "]"})
        draft = f"Measured 20 kg [{scoped}, S9]."
        audit, trace = review_draft(draft, labels, [(scoped, "Fixture", "Measured 20 kg.")])
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["source_ids"], [scoped, "S9"])
        self.assertEqual(claim["verification_status"], "unverifiable")
        self.assertIn("unknown_source_id", claim["reasons"])
        self.assertTrue(audit["has_matching_reference"])
        self.assertEqual([item["value"] for item in trace["items"]], ["20"])
        # The drafting contract still requires exact bracketed labels.
        self.assertFalse(citations_match(draft, labels))

    def test_inline_literal_citations_do_not_assign_evidence(self):
        from harness_citations import citations_match, indexed_source_checks
        from scientific_review import source_reference_checks

        cases = [
            r"Measured 20 kg \[S1].",
            "Measured 20 kg `[S1]`.",
            "Measured 20 kg ``[S1, S2] and `[S9]``.",
        ]
        sources = [("S1", "Fixture", "Measured 20 kg.")]
        for draft in cases:
            with self.subTest(draft=draft):
                audit, trace = review_with_claims(draft, sources)
                row, = trace["items"]
                claim, = audit["claim_audit"]["claims"]
                self.assertEqual(row["status"], "no_cited_excerpt")
                self.assertEqual(draft[row["column_start"]:row["column_end"]], "20")
                self.assertEqual(claim["source_ids"], [])
                self.assertEqual(claim["claim_text"], draft[claim["start"]:claim["end"]])
                self.assertEqual(source_reference_checks(draft, ["S1"]),
                                 {"source_reference_present": False, "unknown_source_ids": []})

        label = "[web-" + "a" * 24 + "-1]"
        allowed = frozenset({label})
        draft = f"Measured 20 kg `{label}`."
        self.assertFalse(citations_match(draft, allowed))
        self.assertFalse(indexed_source_checks(draft, allowed)["source_reference_present"])

    def test_wrapped_inline_code_is_not_a_citation(self):
        from harness_citations import citations_match, indexed_source_checks
        from scientific_review import review_lines, source_reference_checks

        sources = [("S1", "Fixture", "Measured 20 kg.")]
        for newline in ("\n", "\r\n"):
            draft = newline.join(("🙂 Measured 20 kg `example", "[S1]`.", "Measured 20 kg [S1]."))
            lines = list(review_lines(draft))
            self.assertEqual(lines[1], (2, "    `."))
            audit, trace = review_with_claims(draft, sources)
            a, b = trace["items"]
            self.assertEqual((a["line"], a["status"], b["line"], b["status"]),
                             (1, "no_cited_excerpt", 3, "literal_match"))
            for item in audit["claim_audit"]["claims"]:
                self.assertEqual(item["claim_text"], draft[item["start"]:item["end"]])
            scoped = "[web-" + "a" * 24 + "-1]"
            allowed = frozenset({scoped})
            code = newline.join(("Example ``wrapped", scoped + " and a ` tick``."))
            self.assertFalse(citations_match(code, allowed))
            self.assertFalse(indexed_source_checks(code, allowed)["source_reference_present"])
            self.assertTrue(citations_match(code + newline + f"Measured 20 kg {scoped}.", allowed))
            self.assertEqual(
                source_reference_checks(newline.join(("Example `wrapped", "[S1; S9]`.")), ["S1"]),
                {"source_reference_present": False, "unknown_source_ids": []},
            )

    def test_wrapped_code_does_not_cross_structural_boundaries(self):
        from scientific_review import source_reference_checks

        for middle in ("", "## Heading", "Quote.\n> Separate.", "---", "- Another item.",
                       "~~~\nexample\n~~~", "Title\n==="):
            draft = f"Prose with unmatched `tick\n{middle}\nMeasured 20 kg [S1]. Tick`."
            with self.subTest(middle=middle):
                self.assertTrue(source_reference_checks(draft, ["S1"])["source_reference_present"])

    def test_bibliography_is_not_a_citation_for_body_claims(self):
        from harness_citations import audit_indexed_draft, citations_match
        from scientific_review import source_reference_checks

        sources = [("S1", "Fixture", "Measured 20 kg."), ("S2", "Metadata only", "")]
        draft = ("Measured 20 kg.\r\n## Tài liệu nguồn ###\r\n"
                 "- [S1] Fixture (2024), volume 2.\r\n"
                 "### Other entries\r\n- [S2] Metadata only.\r\n"
                 "- [S9] Unknown.\r\n"
                 "```md\r\n## Appendix\r\n[S8]\r\n```\r\n"
                 "- [S1] Another bibliography entry.\r\n")
        check = source_reference_checks(draft, ["S1", "S2"])
        self.assertEqual(check, {"source_reference_present": False, "unknown_source_ids": ["S9"]})
        audit, trace = review_with_claims(draft, sources)
        row, = trace["items"]
        self.assertEqual((row["line"], row["value"], row["status"]), (1, "20", "no_cited_excerpt"))
        self.assertEqual(audit["warnings"], [{"line": 1, "reasons": ["numeric_line_without_source_id"]},
                                              {"line": 6, "reasons": ["unknown_source_id"]}])
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["source_ids"], [])
        self.assertEqual(draft[claim["start"]:claim["end"]], claim["claim_text"])

        # A genuine appendix starts at the bibliography's heading level.
        appendix = draft + "## Appendix\r\nMeasured 20 kg [S1]."
        audit, trace = review_with_claims(appendix, sources)
        self.assertTrue(source_reference_checks(appendix, ["S1", "S2"])["source_reference_present"])
        self.assertEqual(trace["items"][-1]["status"], "literal_match")
        restored = audit["claim_audit"]["claims"][-1]
        self.assertEqual(appendix[restored["start"]:restored["end"]], restored["claim_text"])

        label = "[web-" + "a" * 24 + "-1]"
        index_draft = f"Measured 20 kg.\n## References:\n- {label} Fixture."
        allowed = frozenset({label})
        self.assertFalse(citations_match(index_draft, allowed))
        self.assertFalse(audit_indexed_draft(index_draft, allowed)["has_matching_reference"])
        self.assertTrue(citations_match(index_draft + f"\n## Appendix\n20 kg {label}.", allowed))

    def test_only_exact_bibliography_titles_open_the_section(self):
        from scientific_review import source_reference_checks
        for heading in ("## References and findings", "## Data sources", "    ## References",
                        "See references:", "```md\n## References\n```"):
            with self.subTest(heading=heading):
                draft = heading + "\nMeasured 20 kg [S1]."
                self.assertTrue(source_reference_checks(draft, ["S1"])["source_reference_present"])

    def test_ordinary_citations_adjacent_to_code_and_escapes_remain_usable(self):
        from scientific_review import source_reference_checks

        for draft in ("Value `example` [S1].", "Value `unclosed [S1].",
                      r"Value \\[S1].", r"Value \[S9] [S1]."):
            with self.subTest(draft=draft):
                self.assertEqual(source_reference_checks(draft, ["S1"]),
                                 {"source_reference_present": True, "unknown_source_ids": []})
        _, trace = review_with_claims("Measured `20` kg [S1].", [("S1", "", "Measured 20 kg.")])
        self.assertEqual(trace["items"][0]["status"], "literal_match")

    def test_grouped_citations_do_not_consume_arrays_or_newlines(self):
        for draft in ("Measured values [3, 5].", "Measured [S1, unknown].",
                      "Measured [S1,\nS2].", "Measured [S1, S2x]."):
            with self.subTest(draft=draft):
                self.assertTrue(all(not claim["source_ids"] for claim in self.review(draft)["claims"]))
        claim, = self.review("Measured 20 kg [S1, S1].")["claims"]
        self.assertEqual(claim["source_ids"], ["S1"])
        self.assertEqual(claim["review_status"], "pending_human_review")

    def test_leading_dot_comparator_is_checked_with_exact_offsets(self):
        source = "🙂 Adjusted p-value ≤ .05."
        draft = "1. 🙂 Adjusted p-value > .05 [S1]."
        audit, trace = review_with_claims(draft, [("S1", "Fixture", source)])
        row, = trace["items"]
        witness, = row["matches"]
        self.assertEqual(row["value"], ".05")
        self.assertEqual(row["context_warnings"], ["different_statistical_comparator"])
        self.assertEqual(draft[row["column_start"]:row["column_end"]], ".05")
        self.assertEqual(source[witness["value_start"]:witness["value_end"]], ".05")
        self.assertEqual(source[witness["start"]:witness["end"]], witness["text"])
        self.assertEqual(witness["source_sha256"], hashlib.sha256(source.encode()).hexdigest())
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["verification_status"], "needs_human_review")

    def test_leading_dot_literal_does_not_normalize_or_consume_fragments(self):
        for raw in (".05", "-.05", "−.05", "+.05", ".05%"):
            with self.subTest(raw=raw):
                _, trace = review_with_claims(
                    f"Change {raw} [S1].", [("S1", "Fixture", f"Change {raw}.")])
                item, = trace["items"]
                self.assertEqual(item["value"], raw)
                self.assertEqual(item["status"], "literal_match")
        for spelling in ("0.05", "05", "-.05"):
            with self.subTest(spelling=spelling):
                _, trace = review_with_claims(
                    "Change .05 [S1].", [("S1", "Fixture", f"Change {spelling}.")])
                item, = trace["items"]
                self.assertEqual(item["status"], "not_found_in_cited_excerpts")
        for text in ("v.05", "x-.05", "1..05", "/.05", "p=.05v", "p=.05/6"):
            with self.subTest(text=text):
                self.assertFalse(any(".05" in value for value, _ in number_anchors(text)))

    def test_leading_dot_requires_its_own_local_citation(self):
        audit, trace = review_with_claims(
            "Method described [S1]; adjusted p < .05.",
            [("S1", "Fixture", "Method described.")])
        self.assertEqual(audit["warnings"], [
            {"line": 1, "reasons": ["numeric_clause_without_source_id"]}])
        item, = trace["items"]
        self.assertEqual(item["status"], "no_cited_excerpt")

    def test_repeated_claim_witnesses_hash_one_source_once_and_keep_first_offset(self):
        source = "🙂 Intro. Measured 20 kg. Measured 20 kg. Measured 25 kg."
        unused = "Other document."
        draft = "Measured 20 kg [S1].\nMeasured 25 kg [S1].\nMeasured 20 kg [S1]."
        sources = [("S1", "Fixture", source), ("S2", "Uncited", unused)]
        trace = numeric_trace(draft, sources)
        with (patch("scientific_claims._digest", wraps=_digest) as digest,
              patch("scientific_review.citation_clauses", wraps=citation_clauses) as parse):
            report = claim_audit(draft, sources, references=SOURCE_REF, trace=trace)
        parsed = [call.args[0] for call in parse.call_args_list]
        self.assertEqual(parsed.count(source), 1)
        self.assertNotIn(unused, parsed)
        inputs = [call.args[0] for call in digest.call_args_list]
        self.assertEqual(inputs.count(source), 1)
        self.assertNotIn(unused, inputs)
        claims = report["claims"]
        self.assertEqual(len(claims), 3)
        first = claims[0]["exact_excerpts"][0]
        self.assertEqual(first["text"].strip(), "Measured 20 kg.")
        self.assertEqual(first["text"], source[first["start"]:first["end"]])
        self.assertEqual(first["start"] + 1, source.index("Measured 20 kg."))
        self.assertEqual(first["source_sha256"], hashlib.sha256(source.encode()).hexdigest())
        self.assertEqual(first, claims[2]["exact_excerpts"][0])
        self.assertIn("same_wording_different_integer", claims[0]["reasons"])

    def test_citation_markup_never_joins_word_or_numeric_fragments(self):
        cases = [
            ("Attendance increa[S1]sed.", "Attendance increased."),
            ("Measured 2[S1]0 kg.", "Measured 20 kg."),
            ("Người dân trả l[S1]ời.", "Người dân trả lời."),
            ("Visits increa[S1][S1]sed.", "Visits increased."),
        ]
        for draft, source in cases:
            with self.subTest(draft=draft):
                claim, = self.review(draft, source)["claims"]
                self.assertEqual(claim["verification_status"], "needs_human_review")
                self.assertEqual(claim["source_ids"], ["S1"])
                self.assertNotIn("verbatim_clause_in_cited_excerpt", claim["reasons"])
                self.assertEqual(claim["claim_text"], draft[claim["start"]:claim["end"]])

    def test_questions_do_not_support_assertions_with_the_same_words(self):
        for draft, source in (
            ("Visits increased [S1].", "Visits increased?"),
            ("Visits increased. [S1]", "Visits increased!?"),
            ("Lượt đọc đã tăng [S1].", "Lượt đọc đã tăng？"),
            ("Visits increased [S1].", "Visits increased?."),
        ):
            with self.subTest(draft=draft, source=source):
                claim, = self.review(draft, source)["claims"]
                self.assertEqual(claim["verification_status"], "needs_human_review")
                self.assertNotIn("verbatim_clause_in_cited_excerpt", claim["reasons"])

    def test_question_before_an_assertion_does_not_steal_its_witness(self):
        source = "Visits increased？ Visits increased."
        claim, = self.review("Visits increased [S1].", source)["claims"]
        self.assertEqual(claim["verification_status"], "supported")
        witness, = claim["exact_excerpts"]
        self.assertEqual(witness["text"].strip(), "Visits increased.")
        self.assertEqual(witness["text"], source[witness["start"]:witness["end"]])

    def test_citation_markup_keeps_normal_attribution_and_source_offsets(self):
        source = "🙂 Measured 20 kg."
        for draft in ("🙂 Measured 20 kg[S1].", "🙂 Measured 20 kg. [S1]",
                      "🙂 Measured[S1] 20 kg."):
            with self.subTest(draft=draft):
                claim, = self.review(draft, source)["claims"]
                self.assertEqual(claim["verification_status"], "supported")
                witness, = claim["exact_excerpts"]
                self.assertEqual(witness["text"], source[witness["start"]:witness["end"]])
                self.assertEqual(witness["source_sha256"], hashlib.sha256(source.encode()).hexdigest())

    def test_numeric_mismatch_does_not_hide_unverifiable_source(self):
        for extra, reason in (
            ([], "unknown_source_id"),
            ([("S2", "", "")], "source_missing_excerpt"),
            ([("S2", "", "First excerpt."), ("S2", "", "Second excerpt.")],
             "conflicting_source_identity"),
        ):
            with self.subTest(reason=reason):
                audit, trace = review_with_claims(
                    "Measured 20 kg [S1] [S2].", [("S1", "", "Measured 20 people."), *extra])
                row, = trace["items"]
                claim, = audit["claim_audit"]["claims"]
                self.assertEqual(row["status"], "numeric_context_requires_review")
                self.assertEqual(claim["verification_status"], "unverifiable")
                self.assertEqual(claim["reasons"], [reason, "explicit_numeric_context_mismatch"])
                witness, = claim["exact_excerpts"]
                self.assertEqual(witness["source_id"], "S1")
                self.assertEqual(witness["text"], "Measured 20 people.")

    def test_provenance_offsets_hashes_unicode_and_no_invented_pages(self):
        source = "🙂 Nghiên cứu ghi nhận 20 kg. Kết luận khác."
        draft = "# Results\n\n1. 🙂 Nghiên cứu ghi nhận 20 kg [S1].\n"
        report = self.review(draft, source)
        claim, = report["claims"]
        witness, = claim["exact_excerpts"]
        self.assertEqual(claim["claim_text"], draft[claim["start"]:claim["end"]])
        self.assertEqual(witness["text"], source[witness["start"]:witness["end"]])
        self.assertEqual(witness["source_sha256"], hashlib.sha256(source.encode()).hexdigest())
        self.assertEqual(claim["evidence_ids"], [witness["evidence_id"]])
        self.assertIsNone(witness["page"])
        self.assertEqual(claim["page_references"], [])
        self.assertEqual(self.review(draft, source), report)
        self.assertNotEqual(self.review(draft + "Different.", source)["claims"][0]["claim_id"], claim["claim_id"])

    def test_scope_fences_and_truncation_are_explicit(self):
        report = self.review("# Header\n```\nFake claim 42 [S1].\n```\n" + "Uncited claim.\n" * 130)
        self.assertEqual(report["claim_count"], 130)
        self.assertGreater(len(report["claims"]), 0)
        self.assertLessEqual(len(report["claims"]), 120)
        self.assertEqual(report["omitted_claims"], 130 - len(report["claims"]))
        self.assertTrue(report["truncated"])
        self.assertTrue(all(c["verification_status"] == "unsupported" for c in report["claims"]))

    def test_large_claim_never_overflows_checkpoint_or_slices_source_text(self):
        import json
        draft = ("Một nhận định dài " * 2000) + " [S1]."
        report = self.review(draft)
        self.assertEqual(report["claim_count"], 1)
        self.assertEqual(report["claims"], [])
        self.assertTrue(report["truncated"])
        self.assertLess(len(json.dumps(report, ensure_ascii=False).encode()), 26000)

    def test_missing_reference_is_local_to_claim_and_does_not_borrow_support(self):
        report = self.review("Measured 20 kg [S1]. Separate result 30 kg.")
        self.assertEqual([c["verification_status"] for c in report["claims"]], ["supported", "unsupported"])
        self.assertEqual(report["claims"][1]["source_ids"], [])

    def test_causal_inference_warning_keeps_original_source(self):
        report = self.review("AI gây ra cải thiện [S1].", "AI có tương quan với cải thiện.")
        claim, = report["claims"]
        self.assertIn("causal_inference_requires_review", claim["reasons"])
        self.assertNotEqual(claim["verification_status"], "contradicted")

    def test_conflicting_source_identity_never_supports_a_claim(self):
        audit, _ = review_with_claims("Measured 20 kg [S1].", [
            ("S1", "One", "Measured 20 kg."), ("S1", "Other", "Measured 30 kg.")])
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["verification_status"], "unverifiable")
        self.assertIn("conflicting_source_identity", claim["reasons"])

    def test_structural_warning_is_independent_of_duplicate_source_order(self):
        draft = "Measured 20 kg [S1]."
        versions = [("S1", "One", "Measured 20 kg."), ("S1", "Other", "")]
        for pair in (versions, versions[::-1]):
            with self.subTest(first=pair[0][1]):
                audit, _ = review_with_claims(draft, pair)
                self.assertEqual(audit["warning_lines"], 1)
                self.assertEqual(audit["warnings"], [
                    {"line": 1, "reasons": ["conflicting_source_identity"]}])
        audit, _ = review_with_claims(draft, [versions[0], versions[0]])
        self.assertEqual(audit["warning_lines"], 0)

    def test_conflicting_source_cannot_supply_numeric_witness_in_either_order(self):
        versions = [
            ("S1", "One", "Measured 20 kg."),
            ("S1", "Other", "Measured 20 people."),
        ]
        for pair in (versions, versions[::-1]):
            with self.subTest(first=pair[0][1]):
                audit, trace = review_with_claims("Measured 20 kg [S1].", pair)
                claim, = audit["claim_audit"]["claims"]
                self.assertEqual(claim["verification_status"], "unverifiable")
                self.assertIn("conflicting_source_identity", claim["reasons"])
                self.assertEqual(claim["exact_excerpts"], [])
                self.assertEqual(claim["evidence_ids"], [])
                row, = trace["items"]
                self.assertEqual(row["status"], "no_cited_excerpt")
                self.assertEqual(row["matches"], [])

    def test_conflicting_source_does_not_hide_an_unambiguous_numeric_witness(self):
        sources = [
            ("S1", "One", "Measured 20 kg."),
            ("S1", "Other", "Measured 20 people."),
            ("S2", "Third", "Measured 20 kg."),
            ("S2", "Copy", "Measured 20 kg."),
        ]
        audit, trace = review_with_claims("Measured 20 kg [S1] [S2].", sources)
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["verification_status"], "unverifiable")
        self.assertEqual([w["source_id"] for w in claim["exact_excerpts"]], ["S2"])
        row, = trace["items"]
        self.assertEqual(row["status"], "literal_match")
        self.assertEqual([w["source_id"] for w in row["matches"]], ["S2"])

    def test_one_matching_citation_does_not_clear_the_other_cited_source(self):
        positive = "Visits increased during the trial."
        candidates = [
            ("Visits did not increase during the trial.", "needs_human_review"),
            ("Attendance rose over the trial period.", "needs_human_review"),
            ("", "unverifiable"),
            (positive, "supported"),
        ]
        for other, status in candidates:
            with self.subTest(other=other):
                draft = "Visits increased during the trial [S1] [S2] [S1]."
                sources = [("S1", "Primary", positive), ("S2", "Second", other)]
                audit, _ = review_with_claims(draft, sources)
                claim, = audit["claim_audit"]["claims"]
                self.assertEqual(claim["verification_status"], status)
                self.assertEqual(claim["source_ids"], ["S1", "S2"])
                self.assertEqual(claim["review_status"], "pending_human_review")
                witnesses = claim["exact_excerpts"]
                self.assertEqual([w["source_id"] for w in witnesses],
                                 ["S1", "S2"] if status == "supported" else ["S1"])
                for w in witnesses:
                    original = next(text for ident, _, text in sources if ident == w["source_id"])
                    self.assertEqual(w["text"], original[w["start"]:w["end"]])
                    self.assertEqual(w["source_sha256"], hashlib.sha256(original.encode()).hexdigest())
                if status == "needs_human_review":
                    self.assertIn("other_cited_excerpts_not_matched_verbatim", claim["reasons"])

    def test_one_causal_quote_does_not_clear_a_second_associational_source(self):
        audit, _ = review_with_claims("The intervention leads to higher attendance [S1] [S2].", [
            ("S1", "First", "The intervention leads to higher attendance."),
            ("S2", "Second", "The intervention is associated with higher attendance."),
        ])
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["verification_status"], "needs_human_review")
        self.assertIn("causal_inference_requires_review", claim["reasons"])

    def test_same_wording_with_different_integer_includes_exact_source_witness(self):
        draft = "Số lượt khám là 120 [S1] [S2]."
        sources = [
            ("S1", "First", "Số lượt khám là 120."),
            ("S2", "Second", "Mở đầu. Số lượt khám là 125. Kết luận."),
        ]
        audit, _ = review_with_claims(draft, sources)
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["verification_status"], "needs_human_review")
        self.assertIn("same_wording_different_integer", claim["reasons"])
        self.assertEqual([w["source_id"] for w in claim["exact_excerpts"]], ["S1", "S2"])
        witness = claim["exact_excerpts"][1]
        source = sources[1][2]
        self.assertEqual(witness["text"].strip(), "Số lượt khám là 125.")
        self.assertEqual(witness["text"], source[witness["start"]:witness["end"]])
        self.assertEqual(witness["source_sha256"], hashlib.sha256(source.encode()).hexdigest())
        self.assertEqual(claim["evidence_ids"][1], witness["evidence_id"])

    def test_same_source_with_two_values_requires_human_review(self):
        report = self.review("Recorded 120 visits [S1].",
                             "Recorded 120 visits. Recorded 125 visits.")
        claim, = report["claims"]
        self.assertEqual(claim["verification_status"], "needs_human_review")
        self.assertIn("same_wording_different_integer", claim["reasons"])
        self.assertEqual([w["text"].strip() for w in claim["exact_excerpts"]],
                         ["Recorded 120 visits.", "Recorded 125 visits."])

    def test_integer_comparison_does_not_infer_comparability(self):
        for draft, source in [
            ("Recorded 120 visits [S1].", "Recorded 125 patients."),
            ("Recorded 120 visits [S1].", "Did not record 125 visits."),
            ("Recorded 120 visits in 2024 [S1].", "Recorded 125 visits in 2024."),
            ("Recorded 120 visits [S1].", "Recorded 1,125 visits."),
            ("Recorded 120% [S1].", "Recorded 125 percentage points."),
            ("Recorded 120 visits [S9].", "Recorded 125 visits."),
            ("Recorded 120 visits [S1].", "Recorded 0120 visits."),
        ]:
            with self.subTest(draft=draft, source=source):
                claim, = self.review(draft, source)["claims"]
                self.assertNotIn("same_wording_different_integer", claim["reasons"])

    def test_harness_review_uses_real_excerpts_not_label_placeholder(self):
        from harness_citations import review_draft
        ident = "web-" + "a" * 24 + "-1"
        label = "[" + ident + "]"
        audit, _ = review_draft("Measured 20 kg " + label, {label}, [(ident, "Fixture", "Measured 20 kg.")])
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["verification_status"], "supported")
        self.assertEqual(claim["source_ids"], [ident])
        self.assertNotIn("validated checkpoint excerpt", str(claim))

    def test_indexed_citation_label_does_not_join_numeric_fragments(self):
        from harness_citations import review_draft
        ident = "web-" + "a" * 24 + "-1"
        label = "[" + ident + "]"
        audit, _ = review_draft("Measured 2" + label + "0 kg.", {label},
                                [(ident, "Fixture", "Measured 20 kg.")])
        claim, = audit["claim_audit"]["claims"]
        self.assertEqual(claim["verification_status"], "needs_human_review")
        self.assertEqual(claim["source_ids"], [ident])
        self.assertNotIn("verbatim_clause_in_cited_excerpt", claim["reasons"])

    def test_legacy_role_context_does_not_leak_claim_excerpts(self):
        from scientific_tools import context
        project = {"revision": 1, "sources": [{"title": "Fixture", "text": "Private source wording."}],
                   "draft": "Private source wording [S1]."}
        projected = context("eva", project, {"revision": 1, "operation": "review"})
        self.assertNotIn("Private source wording", projected)
        self.assertNotIn("claim_audit", projected)


if __name__ == "__main__":
    unittest.main()
