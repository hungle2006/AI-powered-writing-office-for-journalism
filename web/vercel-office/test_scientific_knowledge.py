"""Lexical retrieval quality cases with authored answers, not live research receipts."""
import hashlib
import unittest
import unicodedata

from scientific_knowledge import MAX_PASSAGE, _passages, retrieve_passages


class KnowledgePassageTests(unittest.TestCase):
    def assert_receipt(self, hit, original):
        self.assertEqual(hit['text'], original[hit['start']:hit['end']])
        digest = hashlib.sha256(original.encode()).hexdigest()
        self.assertEqual(hit['source_sha256'], digest)
        expected = hashlib.sha256(
            f"{hit['source_id']}:{digest}:{hit['start']}:{hit['end']}".encode()).hexdigest()
        self.assertEqual(hit['evidence_id'], 'ev-' + expected)

    def test_ascii_fast_path_preserves_lexical_boundaries(self):
        from scientific_knowledge import _terms

        self.assertEqual(_terms("Rate_v2: A-B 12.5%\tDATA"), ["rate", "v2", "a", "b", "12", "5", "data"])
        self.assertEqual(_terms("Điểm — CÂY xanh; cafe\u0301 / STRAẞE"), ["diem", "cay", "xanh", "cafe", "strasse"])
        self.assertEqual(_terms("_\r\n"), [])

    def test_fact_at_old_window_seam_is_retrievable_as_one_exact_excerpt(self):
        text = 'background ' * 44 + 'Đà Nẵng ghi nhận 101.112.656 người.'
        self.assertLess(text.index('Đà'), MAX_PASSAGE)
        self.assertGreater(text.index('101.112.656'), MAX_PASSAGE)
        hits = retrieve_passages([('S1', 'Population', text)], 'Đà Nẵng 101.112.656 người')
        complete = [h for h in hits if 'Đà Nẵng ghi nhận 101.112.656 người.' in h['text']]
        self.assertTrue(complete)
        for hit in hits:
            self.assert_receipt(hit, text)

    def test_overlap_is_bounded_whole_words_and_does_not_cross_oversized_token(self):
        text = '🙂 ' + 'kết quả ' * 180 + 'z' * 501 + ' Đà Nẵng 12 kg.'
        spans = list(_passages(text))
        self.assertGreater(len(spans), 2)
        for start, end, excerpt in spans:
            self.assertEqual(excerpt, text[start:end])
            self.assertLessEqual(end - start, MAX_PASSAGE)
            self.assertTrue(start == 0 or text[start - 1].isspace())
            self.assertTrue(end == len(text) or text[end].isspace())
            self.assertNotIn('z', excerpt)
        self.assertEqual(spans[-1][2], 'Đà Nẵng 12 kg.')
        self.assertEqual(len({(s, e) for s, e, _ in spans}), len(spans))

    def test_long_word_does_not_cause_nonprogressing_or_oversized_overlap(self):
        text = 'a' * 499 + ' b ' + 'c' * 499 + ' d'
        spans = list(_passages(text))
        self.assertEqual([value for _, _, value in spans], ['a' * 499, 'b', 'c' * 499, 'd'])
        self.assertTrue(all(end - start <= MAX_PASSAGE for start, end, _ in spans))

    def test_authored_lexical_gold_cases_report_exact_scope_and_recall(self):
        # Answers are literal phrases authored here. No semantic relation, external
        # factual truth, model inference or Production precision is being measured.
        cases = [
            ('Đà Nẵng', 'da nang', 'Đà Nẵng ghi nhận 101.112.656 người.'),
            ('Hà Nội', 'ha noi', 'Hà Nội đo được 12 kg trong thí nghiệm.'),
            ('Tuổi thọ', 'tuoi tho', 'Tuổi thọ ghi nhận trong bảng là 74 năm.'),
            ('Giáo dục', 'giao duc', 'Giáo dục có cỡ mẫu 32 học sinh.'),
            ('Water quality', 'water quality', 'Water quality measurement was 8 mg/L.'),
            ('Urban transport', 'urban transport', 'Urban transport survey used 140 trips.'),
        ]
        true_positive = false_positive = false_negative = 0
        for title, query, fact in cases:
            text = 'background ' * 44 + fact
            sources = [('S1', 'Selected source', text),
                       ('S2', 'Unrelated', 'A different topic with unrelated words.')]
            hits = retrieve_passages(sources, query)
            found = any(fact in h['text'] and h['source_id'] == 'S1' for h in hits)
            true_positive += int(found)
            false_negative += int(not found)
            false_positive += int(any(h['source_id'] != 'S1' for h in hits))
            for hit in hits:
                self.assert_receipt(hit, text)
        self.assertEqual((true_positive, false_positive, false_negative), (6, 0, 0))
        self.assertEqual(true_positive / (true_positive + false_positive), 1.0)
        self.assertEqual(true_positive / (true_positive + false_negative), 1.0)


class KnowledgeRelevanceTests(unittest.TestCase):
    def test_historical_and_separate_bilingual_corpus_metrics(self):
        from benchmark_knowledge_quality import CASES, ADDITIONAL_CASES, evaluate, summarize
        original = evaluate(cases=CASES)
        self.assertEqual(summarize(original, 1), {
            "queries_with_full_excerpt": 7, "answerable_queries": 7,
            "relevant_passages": 7, "returned_passages": 7})
        self.assertEqual(summarize(original, 3), {
            "queries_with_full_excerpt": 7, "answerable_queries": 7,
            "relevant_passages": 7, "returned_passages": 10})
        extra = evaluate(cases=ADDITIONAL_CASES)
        self.assertEqual(summarize(extra, 3), {
            "queries_with_full_excerpt": 9, "answerable_queries": 9,
            "relevant_passages": 9, "returned_passages": 9})
        self.assertFalse(any(row['relevant'] for row in original + extra if not row['answerable']))

    def test_explicit_absence_is_returned_when_the_query_asks_for_it(self):
        text = 'River level data were not reported in 2024.'
        source = [('S1', 'Report', text)]
        self.assertEqual(retrieve_passages(source, 'river level 2024'), [])
        hits = retrieve_passages(source, 'river level data not reported 2024')
        self.assertEqual([h['text'] for h in hits], [text])

    def test_negative_result_is_not_mistaken_for_missing_measurement(self):
        text = 'Treatment did not improve mortality in 2025: the difference was 0%.'
        self.assertEqual(retrieve_passages([('S1', 'Trial', text)], 'treatment mortality 2025')[0]['text'], text)

    def test_other_absent_metric_does_not_hide_a_relevant_positive_sentence(self):
        text = 'River water level 2024 was 2 m. Temperature data were unavailable.'
        hits = retrieve_passages([('S1', 'Report', text)], 'river water level 2024')
        self.assertEqual([h['text'] for h in hits], [text])

    def test_aliases_preserve_change_direction_and_urban_qualifier(self):
        self.assertEqual(retrieve_passages([('S1', 'Report', 'Canopy decreased in 2024.')],
                                           'canopy increased 2024'), [])
        self.assertEqual(retrieve_passages([('S1', 'Report', 'Rural canopy was 24%.')],
                                           'urban canopy'), [])
        hit = retrieve_passages([('S1', 'Report', 'Tán cây tăng trong năm 2024.')],
                                'canopy increased 2024')[0]
        self.assertEqual(hit['text'], 'Tán cây tăng trong năm 2024.')

    def test_incomplete_overlap_and_wrong_year_abstain_instead_of_topical_match(self):
        self.assertEqual(retrieve_passages([('S1', 'Report', 'Soil lead concentration was 4 mg/kg in 2024.')],
                                           'soil mercury concentration 2024'), [])
        self.assertEqual(retrieve_passages([('S1', 'Report', 'Đà Nẵng ghi nhận lượng mưa 240 mm năm 2023.')],
                                           'da nang luong mua 2024'), [])

    def test_signed_or_compound_number_must_match_as_one_literal(self):
        cases = [
            ("temperature -12", "Temperature was -12.", "Temperature was 12."),
            ("temperature +12", "Temperature was +12.", "Temperature was -12."),
            ("life expectancy 74.736", "Life expectancy was 74.736.",
             "Life expectancy was 736.74. Other values were 74 and 736."),
            ("lượng mưa 12,5", "Lượng mưa đạt 12,5 mm.", "Lượng mưa đạt 12.5 mm."),
            ("population 101.112.656", "Population was 101.112.656.",
             "Population was 101.112.656.000."),
        ]
        for query, exact, distractor in cases:
            with self.subTest(query=query):
                hits = retrieve_passages([("S2", "", distractor), ("S1", "", exact)], query)
                self.assertEqual([h["source_id"] for h in hits], ["S1"])
                KnowledgePassageTests().assert_receipt(hits[0], exact)
                self.assertEqual(retrieve_passages([("S2", "", distractor)], query), [])

    def test_scientific_notation_requires_one_complete_literal(self):
        cases = [
            ("threshold 1e-6", "Ngưỡng threshold: 1e-6.", "Threshold labels were 1e and 6."),
            ("estimate −.5E−3", "Estimate was −.5E−3.", "Estimate codes were 5e and 3."),
            ("response 2.4e+3%", "Response was 2.4e+3 percent.", "Response values: 2% and code 4e and 3."),
            ("estimate 1e-6 – 2e-6", "Estimate was 1e-6 – 2e-6.", "Estimates: 1e-6 and 2e-6, reported separately."),
        ]
        for query, exact, distractor in cases:
            with self.subTest(query=query):
                hits = retrieve_passages([("S2", "", distractor), ("S1", "", exact)], query)
                self.assertEqual([h["source_id"] for h in hits], ["S1"])
                KnowledgePassageTests().assert_receipt(hits[0], exact)

    def test_rejects_partial_and_malformed_exponent_values(self):
        for query, text in [
            ("threshold 1e-6", "Threshold was 1e-60; label 6."),
            ("threshold 1e-6", "Threshold was 1e-6.5; label 6."),
            ("threshold 1e-6", "Threshold was 1e-6x; label 6."),
            ("threshold 6", "Threshold was 1e-6."),
            ("threshold 1", "Threshold was 1e-6."),
            ("response 2.4e+3%", "Response was 2.4e+3 percentage points."),
        ]:
            with self.subTest(query=query, text=text):
                self.assertEqual(retrieve_passages([("S1", "", text)], query), [])

    def test_unsigned_integer_is_not_a_fragment_of_another_number(self):
        cases = [
            ("temperature 12", "Temperature was 12.", "Temperature was −12."),
            ("temperature 12", "Temperature was 12.", "Temperature was +12."),
            ("lượng mưa 12", "Lượng mưa đạt 12 mm.", "Lượng mưa đạt 12,5 mm."),
            ("outcomes 12", "Outcomes: 12 of 24.", "Outcomes: 12/24."),
            ("coverage 12", "Coverage was 12%.", "Coverage was 12.000%."),
        ]
        for query, exact, distractor in cases:
            with self.subTest(query=query, distractor=distractor):
                hits = retrieve_passages([("S2", "", distractor), ("S1", "", exact)], query)
                self.assertEqual([h["source_id"] for h in hits], ["S1"])
                KnowledgePassageTests().assert_receipt(hits[0], exact)
                self.assertEqual(retrieve_passages([("S2", "", distractor)], query), [])

    def test_leading_decimal_point_is_not_dropped_or_normalized(self):
        cases = [
            ("threshold .05", "Threshold was .05.", ("Threshold was 05.", "Threshold was 0.05.")),
            ("threshold 05", "Threshold was 05.", ("Threshold was .05.", "Threshold was 0.05.")),
            ("estimate -.05", "Estimate was -.05.", ("Estimate was .05.", "Estimate was +.05.", "Estimate was 05.")),
            ("estimate −.05", "Estimate was −.05.", ("Estimate was .05.", "Estimate was -.05.")),
            ("response .05%", "Response was .05 percent.", ("Response was 05%.", "Response was .05 percentage points.")),
            ("response 05%", "Response was 05%.", ("Response was .05%.",)),
        ]
        for query, exact, distractors in cases:
            with self.subTest(query=query):
                sources = [(f"S{i+2}", "", text) for i, text in enumerate(distractors)]
                hits = retrieve_passages(sources + [("S1", "", exact)], query)
                self.assertEqual([hit["source_id"] for hit in hits], ["S1"])
                KnowledgePassageTests().assert_receipt(hits[0], exact)
                self.assertEqual(retrieve_passages(sources, query), [])

    def test_range_literal_is_not_a_scalar_endpoint(self):
        cases = [
            ("temperature 8", "Temperature was 8.", "Temperature was 8-12."),
            ("temperature 8", "Temperature was 8.", "Temperature was 8–12mm."),
            ("temperature 12", "Temperature was 12.", "Temperature was 8–12."),
            ("temperature -12", "Temperature was -12.", "Temperature was 8 -12."),
            ("nhiệt độ −12", "Nhiệt độ là −12.", "Nhiệt độ là −8–−12."),
            ("response 12%", "Response was 12%.", "Response was 8 – 12%."),
            ("response .05%", "Response was .05%.", "Response was .02–.05%."),
            ("date 01", "Date was 01.", "Date was 2025-01-12."),
            ("response 8–12%", "Response was 8–12 percent.", "Response was 8 then 12%."),
            ("response 8 – 12%", "Response was 8 – 12%.", "Response was 8 – 12 percentage points."),
            ("temperature 8-12", "Temperature was 8-12.", "Temperature was 8–12."),
        ]
        for query, exact, distractor in cases:
            with self.subTest(query=query, distractor=distractor):
                hits = retrieve_passages([("S2", "", distractor), ("S1", "", exact)], query)
                self.assertEqual([hit["source_id"] for hit in hits], ["S1"])
                KnowledgePassageTests().assert_receipt(hits[0], exact)
                self.assertEqual(retrieve_passages([("S2", "", distractor)], query), [])

    def test_repeated_rate_units_keep_range_endpoints_together(self):
        cases = [
            ("response 12%", "Response was 12%.", "Response was 8%–12%."),
            ("response 8%", "Response was 8%.", "Response was 8%–12%."),
            ("response -12%", "Response was -12%.", "Response was 8%-12%."),
            ("response .05%", "Response was .05%.", "Response was .02% – .05%."),
            ("response 8%–12%", "Response was 8%–12%.", "Response was 8% and 12%."),
            ("phản hồi 12 điểm phần trăm", "Phản hồi là 12 điểm phần trăm.",
             "Phản hồi là 8 điểm phần trăm – 12 điểm phần trăm."),
            ("phản hồi 12 phần trăm", "Phản hồi là 12 phần trăm.",
             "Phản hồi là 8 phần trăm – 12 phần trăm."),
            ("response 12%", "Response was 12%.", "Response was 8%–10%–12%."),
        ]
        for query, exact, distractor in cases:
            with self.subTest(query=query, distractor=distractor):
                hits = retrieve_passages([("S2", "", distractor), ("S1", "", exact)], query)
                self.assertEqual([hit["source_id"] for hit in hits], ["S1"])
                KnowledgePassageTests().assert_receipt(hits[0], exact)
                self.assertEqual(retrieve_passages([("S2", "", distractor)], query), [])

    def test_explicit_uncertainty_is_not_two_standalone_numbers(self):
        cases = [
            ("estimate 12", "Estimate was 12.", "Estimate was 12 ± 2."),
            ("estimate 2", "Estimate was 2.", "Estimate was 12 ± 2."),
            ("estimate 12 ± 2", "Estimate was 12 ± 2.", "Estimate was 12 and 2."),
            ("estimate .05%", "Estimate was .05%.", "Estimate was .05% ± .01%."),
            ("estimate .01%", "Estimate was .01%.", "Estimate was .05% ± .01%."),
            ("estimate .05% ± .01%", "Estimate was .05% ± .01%.",
             "Estimate was .05% and .01%."),
            ("ước lượng −12", "Ước lượng là −12.", "Ước lượng là −12\u202f±\u202f2."),
            ("estimate 12%", "Estimate was 12%.", "Estimate was 12 ± 2%."),
            ("estimate 12 ± 2%", "Estimate was 12 ± 2%.",
             "Estimate was 12 ± 2 percentage points."),
        ]
        for query, exact, distractor in cases:
            with self.subTest(query=query, distractor=distractor):
                hits = retrieve_passages([("S2", "", distractor), ("S1", "", exact)], query)
                self.assertEqual([hit["source_id"] for hit in hits], ["S1"])
                KnowledgePassageTests().assert_receipt(hits[0], exact)
                self.assertEqual(retrieve_passages([("S2", "", distractor)], query), [])

    def test_uncertainty_split_at_passage_boundary_cannot_match_partial_value(self):
        source = "aa " + "response " * 55 + "8% ± 2%" + " response" * 30
        self.assertTrue(any(passage.endswith("8%") for _, _, passage in _passages(source)))
        sources = [("S1", "", source)]
        self.assertEqual(retrieve_passages(sources, "response 8%"), [])
        self.assertEqual(retrieve_passages(sources, "response 2%"), [])
        hits = retrieve_passages(sources, "response 8% ± 2%")
        self.assertTrue(hits)
        self.assertTrue(all("8% ± 2%" in hit["text"] for hit in hits))
        for hit in hits:
            KnowledgePassageTests().assert_receipt(hit, source)

    def test_split_repeated_unit_range_does_not_create_partial_witness(self):
        source = "aa " + "response " * 55 + "8% – 12%" + " response" * 30
        self.assertTrue(any(passage.endswith("8%") for _, _, passage in _passages(source)))
        sources = [("S1", "", source)]
        self.assertEqual(retrieve_passages(sources, "response 8%"), [])
        self.assertEqual(retrieve_passages(sources, "response 12%"), [])
        hits = retrieve_passages(sources, "response 8% – 12%")
        self.assertTrue(hits)
        self.assertTrue(all("8% – 12%" in hit["text"] for hit in hits))
        for hit in hits:
            KnowledgePassageTests().assert_receipt(hit, source)

    def test_split_range_does_not_make_a_scalar_at_passage_edge(self):
        source = "aa " + "response " * 55 + "8 – 12%" + " response" * 30
        self.assertTrue(any(passage.endswith("8") for _, _, passage in _passages(source)))
        sources = [("S1", "", source)]
        self.assertEqual(retrieve_passages(sources, "response 8"), [])
        self.assertEqual(retrieve_passages(sources, "response 12%"), [])
        hits = retrieve_passages(sources, "response 8 – 12%")
        self.assertTrue(hits)
        self.assertTrue(all("8 – 12%" in hit["text"] for hit in hits))

    def test_explicit_rate_needs_the_same_number_and_adjacent_unit(self):
        cases = [
            ("response 12%", "Response was 12%.", "Response was 12 people."),
            ("response 12%", "Response was 12 percent.", "Response was 12 percentage points."),
            ("response 12%", "Response was 12 %.", "Response was 12 people; coverage was 8%."),
            ("response 12%", "Response was 12%.", "Response was 12 percentage point estimate."),
            ("response -12%", "Response was -12 percent.", "Response was -12 people and +12%."),
            ("response 12.5%", "Response was 12.5%.", "Response was 12.5 points and 12.05%."),
            ("phản hồi 12%", "Phản hồi là 12 phần trăm.", "Phản hồi là 12 điểm phần trăm."),
            ("phản hồi 12%", "Phản hồi là 12 PHẦN TRĂM.", "Phản hồi là 12 người."),
            ("phản hồi 12%", unicodedata.normalize("NFD", "Phản hồi là 12 phần trăm."),
             unicodedata.normalize("NFD", "Phản hồi là 12 điểm phần trăm.")),
            ("response 12% 8%", "Response was 12% then 8%.", "Response was 12% then 8 people."),
            # Keep lexical coverage high enough to exercise the explicit unit gate.
            ("response survey cohort median change baseline measured 12 percentage points",
             "Response survey cohort median change baseline measured 12 percentage points.",
             "Response survey cohort median change baseline measured 12 percent; percentage points were unreported."),
            ("phản hồi khảo sát nhóm trung vị năm 2024 là 12 điểm phần trăm",
             "Phản hồi khảo sát nhóm trung vị năm 2024 là 12 điểm phần trăm.",
             "Phản hồi khảo sát nhóm trung vị năm 2024 là 12 phần trăm; điểm phần trăm chưa có."),
        ]
        for query, exact, distractor in cases:
            with self.subTest(query=query, distractor=distractor):
                hits = retrieve_passages([("S2", "", distractor), ("S1", "", exact)], query)
                self.assertEqual([h["source_id"] for h in hits], ["S1"])
                KnowledgePassageTests().assert_receipt(hits[0], exact)

    def test_rate_unit_split_at_passage_boundary_does_not_become_percent(self):
        text = "response " * 54 + "was 12 percent" + " points" + " response" * 30
        self.assertTrue(any(value.endswith("12 percent") for _, _, value in _passages(text)))
        self.assertEqual(retrieve_passages([("S1", "", text)], "response 12%"), [])

    def test_plain_number_can_still_match_different_measurement_units(self):
        hits = retrieve_passages([("S1", "", "Response was 12 people."),
                                  ("S2", "", "Response was 12 percentage points.")], "response 12")
        self.assertEqual({hit["source_id"] for hit in hits}, {"S1", "S2"})

    def test_long_bilingual_excerpt_and_absence_keep_exact_source_receipts(self):
        text = 'Nội dung ngoài phạm vi.\n' * 60 + '🙂 Tán cây trong khu dân cư đạt 24% năm 2024.'
        hits = retrieve_passages([('S9', 'Báo cáo', text)], 'tree canopy residential 2024')
        self.assertEqual(len(hits), 1)
        KnowledgePassageTests().assert_receipt(hits[0], text)
        self.assertEqual(hits[0]['source_id'], 'S9')
        self.assertEqual(hits[0]['query_coverage'], 1.0)

    def test_runtime_reports_lexical_abstention_without_cross_scope_fallback(self):
        from scientific_runtime import run
        project = {'revision': 4, 'sources': [
            {'title': 'Selected report', 'text': 'River level 2024 data were not available.'},
            {'title': 'Excluded report', 'text': 'River level 2024 was 2 m.'}], 'draft': ''}
        result = run(project, {'operation': 'knowledge', 'parameters': {
            'query': 'river level 2024', 'source_ids': ['S1']}})
        self.assertTrue(result['abstained'])
        self.assertEqual(result['abstention_reason'], 'no_passage_meets_relevance_policy')
        self.assertEqual(result['matches'], [])
        self.assertEqual(result['source_scope'], ['S1'])
        self.assertEqual(result['project_revision'], 4)
        self.assertEqual(result['llm_calls'], 0)
        self.assertEqual(result['ai_tokens'], 0)
        self.assertFalse(result['network_used'])


if __name__ == '__main__':
    unittest.main()
