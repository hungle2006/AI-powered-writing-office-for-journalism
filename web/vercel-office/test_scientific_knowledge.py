"""Lexical retrieval quality cases with authored answers, not live research receipts."""
import hashlib
import unittest

from scientific_knowledge import MAX_PASSAGE, _passages, retrieve_passages


class KnowledgePassageTests(unittest.TestCase):
    def assert_receipt(self, hit, original):
        self.assertEqual(hit['text'], original[hit['start']:hit['end']])
        digest = hashlib.sha256(original.encode()).hexdigest()
        self.assertEqual(hit['source_sha256'], digest)
        expected = hashlib.sha256(
            f"{hit['source_id']}:{digest}:{hit['start']}:{hit['end']}".encode()).hexdigest()
        self.assertEqual(hit['evidence_id'], 'ev-' + expected)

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


if __name__ == '__main__':
    unittest.main()
