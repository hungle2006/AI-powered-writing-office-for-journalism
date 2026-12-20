import re
import tempfile
import unittest
from pathlib import Path

from services.local_engine.exports import prepare_review, render
from services.local_engine.files import FolderGrant, csv_evidence


def bibtex_fields(text):
    """Read fields the way BibTeX does: braces delimit values and a backslash never escapes them."""
    records = []
    for start in [m.end() for m in re.finditer(r'@misc\{', text)]:
        key_end = text.index(',', start)
        position, fields = key_end + 1, {}
        while True:
            match = re.compile(r'\s*([a-z]+) = \{').match(text, position)
            if not match:
                break
            depth, cursor = 1, match.end()
            while depth:
                depth += {'{': 1, '}': -1}.get(text[cursor], 0)
                cursor += 1
            fields[match.group(1)] = text[match.end():cursor - 1]
            position = cursor + (text[cursor] == ',')
        records.append(fields)
    return records


class BibtexBraces(unittest.TestCase):
    def test_source_and_location_braces_cannot_close_or_add_bibtex_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            name = 'notes}, author = {Injected.csv'
            (folder / name).write_text('điểm\n1.5\n2.5\n', encoding='utf-8')
            with FolderGrant(folder) as grant:
                pack = csv_evidence(grant, name, split='test')
        pack['facts'][0]['location']['sheet'] = '}, year = {1999'
        ids = [pack['facts'][0]['id']]
        approval = prepare_review(pack, 'Nguồn', ids)['review_sha256']
        text = render(pack, 'Nguồn', ids, format='bibtex', approved_sha256=approval).decode()
        records = bibtex_fields(text)
        self.assertEqual(len(records), 1)
        self.assertEqual(sorted(records[0]), ['note', 'title'])
        self.assertIn('Injected.csv', records[0]['title'])
        self.assertIn('1999', records[0]['note'])
        self.assertIn(pack['source_sha256'], records[0]['note'])
        self.assertEqual(text.count('{'), text.count('}'))


if __name__ == '__main__':
    unittest.main()
