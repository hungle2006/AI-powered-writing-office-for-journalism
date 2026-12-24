import copy
import csv
import hashlib
import io
import json
from html.parser import HTMLParser
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
import zipfile

from services.local_engine.documents import extract
from services.local_engine.exports import _text, prepare_review, render
from services.local_engine.files import Denied, FolderGrant, csv_evidence


class Exports(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / 'source'
        self.source.mkdir()
        (self.source / 'scores.csv').write_text('score\n1.1\n2.3\n', encoding='utf-8')
        with FolderGrant(self.source) as grant:
            self.pack = csv_evidence(grant, 'scores.csv', split='test')
        self.ids = [self.pack['facts'][0]['id']]
        self.title = 'Kết quả kiểm tra'
        self.review = prepare_review(self.pack, self.title, self.ids)

    def tearDown(self):
        self.tmp.cleanup()

    def export(self, format, **kwargs):
        return render(kwargs.get('pack', self.pack), self.title, self.ids,
                      format=format, approved_sha256=self.review['review_sha256'])

    def test_native_text_validator_preserves_character_rules(self):
        for ch in [*map(chr,range(256)), "\ud800", "\udfff", "\ufffe", "\uffff", "\U0001f600"]:
            invalid=ord(ch)<32 and ch not in "\n\r\t" or 0xD800<=ord(ch)<=0xDFFF or ord(ch) in (0xFFFE,0xFFFF)
            if invalid:
                with self.assertRaises(Denied): _text(ch)
            else:
                self.assertEqual(_text(ch),ch)

    def test_real_docx_roundtrip_and_provenance(self):
        raw = self.export('docx')
        self.assertTrue(raw.startswith(b'PK'))
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            self.assertEqual(set(archive.namelist()), {'[Content_Types].xml', '_rels/.rels', 'word/document.xml'})
            for name in archive.namelist():
                ET.fromstring(archive.read(name))
            self.assertNotIn(b'TargetMode', archive.read('_rels/.rels'))
        (self.root / 'report.docx').write_bytes(raw)
        with FolderGrant(self.root) as grant:
            result = extract(grant, 'report.docx')
        text = '\n'.join(f['text'] for f in result['facts'])
        for expected in (self.title, self.ids[0], self.pack['source_sha256'], 'mean: 1.7', 'split: test', self.review['review_sha256']):
            self.assertIn(expected, text)
        self.assertEqual(raw, self.export('docx'))

    def test_selection_acknowledgement_bound_to_content(self):
        changed = copy.deepcopy(self.pack)
        changed['facts'][0]['mean'] = '999'
        with self.assertRaises(Denied):
            self.export('docx', pack=changed)
        for wrong in (None, '', '0'*64, 'é'*64):
            with self.assertRaises(Denied):
                render(self.pack, self.title, self.ids, format='docx', approved_sha256=wrong)
        detached = self.review['content']['facts'][0]['location'].copy()
        self.pack['facts'][0]['location']['changed'] = 'value'
        self.assertEqual(self.review['content']['facts'][0]['location'], detached)

    def test_untrusted_text_never_becomes_latex_or_html(self):
        pack = copy.deepcopy(self.pack)
        pack['facts'][0]['text'] = '\\input{/private/secret} <img src="https://bad.invalid"> [go](https://bad.invalid) # fake'
        approval = prepare_review(pack, self.title, self.ids)['review_sha256']
        tex = render(pack, self.title, self.ids, format='latex', approved_sha256=approval).decode()
        self.assertNotIn('\\input{', tex)
        self.assertIn('\\textbackslash{}input\\{', tex)
        md = render(pack, self.title, self.ids, format='markdown', approved_sha256=approval).decode()
        self.assertNotIn('<img', md)
        self.assertNotIn('[go](', md)
        self.assertIn('&lt;img', md)

    def test_bibtex_is_declared_local_evidence_without_invented_metadata(self):
        text = self.export('bibtex').decode()
        self.assertIn('@misc{ev', text)
        self.assertIn('scores.csv', text)
        self.assertIn(self.pack['source_sha256'], text)
        self.assertIn('verification pending', text)
        for field in ('author =', 'doi =', 'url =', 'year ='):
            self.assertNotIn(field, text)

    def test_rejects_bad_provenance_and_output_text(self):
        invalid = []
        for key, value in [('source_sha256', 'bad'), ('network_used', True), ('status', 'approved')]:
            bad = copy.deepcopy(self.pack)
            bad[key] = value
            invalid.append(bad)
        for key, value in [('source', '../scores.csv'), ('sha256', 'b'*64), ('text', '\x00bad'), ('location', {}), ('text', 'x'*4001)]:
            bad = copy.deepcopy(self.pack)
            bad['facts'][0][key] = value
            invalid.append(bad)
        bad = copy.deepcopy(self.pack)
        bad['facts'].append(copy.deepcopy(bad['facts'][0]))
        invalid.append(bad)
        for bad in invalid:
            with self.assertRaises(Denied):
                prepare_review(bad, self.title, self.ids)
        for ids in ([], self.ids*2, ['ev-'+'b'*64]):
            with self.assertRaises(Denied):
                prepare_review(self.pack, self.title, ids)


    def test_html_is_standalone_passive_document_with_exact_evidence(self):
        class Document(HTMLParser):
            def __init__(self):
                super().__init__()
                self.tags, self.attributes, self.text = [], [], []
            def handle_starttag(self, tag, attrs):
                self.tags.append(tag)
                self.attributes.extend(attrs)
            def handle_data(self, data):
                self.text.append(data)
        attack = '</pre><img src="https://bad.invalid" onerror="alert(1)"><script>alert(1)</script>'
        title = '</title><iframe src="https://bad.invalid"> Kết quả'
        pack = copy.deepcopy(self.pack)
        pack['facts'][0]['text'] = attack
        pack['facts'][0]['method'] = '<a href="javascript:alert(1)">fake</a>'
        pack['facts'][0]['location']['document'] = '</pre><object data="https://bad.invalid">'
        approval = prepare_review(pack, title, self.ids)['review_sha256']
        raw = render(pack, title, self.ids, format='html', approved_sha256=approval)
        document = Document()
        document.feed(raw.decode('utf-8'))
        self.assertEqual(set(document.tags), {'html', 'head', 'meta', 'title', 'body', 'main', 'h1', 'pre'})
        attributes = dict(document.attributes)
        self.assertEqual(attributes['http-equiv'], 'Content-Security-Policy')
        self.assertTrue(any(name == 'content' and "default-src 'none'" in value
                            and "base-uri 'none'" in value and "form-action 'none'" in value
                            for name, value in document.attributes))
        self.assertFalse(any(name in ('src', 'href', 'onerror', 'onclick') for name, _ in document.attributes))
        visible = '\n'.join(document.text)
        for value in (attack, title, self.ids[0], self.pack['source_sha256'], approval, 'mean: 1.7'):
            self.assertIn(value, visible)
        self.assertEqual(raw, render(pack, title, self.ids, format='html', approved_sha256=approval))

    def test_csv_roundtrip_preserves_unicode_metrics_and_declared_provenance(self):
        raw = self.export('csv')
        self.assertTrue(raw.startswith(b'\xef\xbb\xbf'))
        rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        for key in ('id', 'source', 'sha256', 'header', 'split', 'mean'):
            self.assertEqual(row[key], self.pack['facts'][0][key])
        self.assertEqual(row['title'], self.title)
        self.assertEqual(row['review_sha256'], self.review['review_sha256'])
        self.assertEqual(json.loads(row['location']), self.pack['facts'][0]['location'])
        self.assertIn('not been independently verified', row['notice'])
        self.assertIn('[text]', row['csv_text_escaping'])
        self.assertEqual(raw, self.export('csv'))

    def test_csv_neutralizes_formula_and_control_prefixes_without_changing_review(self):
        dangerous = ('=1+1', '+SUM(1,2)', '-1+2', '@SUM(1,2)', '\t=1+1', '\r=1+1',
                     '\n=1+1', '  =1+1', '＝1+1', '＋SUM(1,2)', '－1+2', '＠SUM(1,2)',
                     '\ufeff =1+1', '\u200b=1+1')
        for text in dangerous:
            with self.subTest(text=text):
                pack = copy.deepcopy(self.pack)
                pack['facts'][0]['text'] = text
                pack['facts'][0]['mean'] = '-1.70e-2'
                pack['facts'][0]['max'] = '-1+2'
                title = '=HYPERLINK("https://bad.invalid")'
                review = prepare_review(pack, title, self.ids)
                raw = render(pack, title, self.ids, format='csv', approved_sha256=review['review_sha256'])
                row = next(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
                self.assertEqual(row['text'], '[text] ' + text)
                self.assertEqual(row['title'], '[text] ' + title)
                self.assertEqual(row['mean'], '-1.70e-2')
                self.assertEqual(row['max'], '[text] -1+2')
                self.assertEqual(review['content']['facts'][0]['text'], text)
                self.assertEqual(pack['facts'][0]['text'], text)
        # Commas, quotes and newlines cannot inject extra spreadsheet cells/rows.
        pack = copy.deepcopy(self.pack)
        pack['facts'][0]['text'] = 'quote ",;\n=1+1'
        review = prepare_review(pack, self.title, self.ids)
        raw = render(pack, self.title, self.ids, format='csv', approved_sha256=review['review_sha256'])
        rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
        self.assertEqual(len(rows), 1)
        self.assertNotIn(None, rows[0])
        self.assertEqual(rows[0]['text'], pack['facts'][0]['text'])

    def test_html_and_csv_only_include_explicitly_selected_evidence(self):
        pack = copy.deepcopy(self.pack)
        omitted = copy.deepcopy(pack['facts'][0])
        omitted['id'] = 'ev-' + 'c' * 64
        omitted['text'] = 'Private excerpt outside the selected set'
        pack['facts'].append(omitted)
        approval = prepare_review(pack, self.title, self.ids)['review_sha256']
        for format in ('html', 'csv'):
            raw = render(pack, self.title, self.ids, format=format, approved_sha256=approval)
            self.assertNotIn(omitted['id'].encode(), raw)
            self.assertNotIn(omitted['text'].encode(), raw)
            self.assertIn(self.ids[0].encode(), raw)

    def test_new_formats_require_exact_approval_and_cli_writes_actual_files(self):
        pack_path = self.root / 'evidence.json'
        pack_path.write_text(json.dumps(self.pack), encoding='utf-8')
        for format, suffix in (('html', '.html'), ('csv', '.csv')):
            with self.subTest(format=format):
                with self.assertRaises(Denied):
                    render(self.pack, self.title, self.ids, format=format, approved_sha256=None)
                changed = copy.deepcopy(self.pack)
                changed['facts'][0]['mean'] = '99'
                with self.assertRaises(Denied):
                    self.export(format, pack=changed)
                target = self.root / ('evidence-notes' + suffix)
                command = [sys.executable, '-m', 'services.local_engine.exports', '--pack', str(pack_path),
                           '--title', self.title, '--evidence', self.ids[0], '--format', format,
                           '--approve-review-sha', self.review['review_sha256'], '--output', str(target)]
                result = subprocess.run(command, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(target.read_bytes(), self.export(format))
                self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
                self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)

    def test_cli_review_then_export_and_exclusive_private_output(self):
        pack_path = self.root / 'evidence.json'
        pack_path.write_text(json.dumps(self.pack), encoding='utf-8')
        digest = hashlib.sha256(pack_path.read_bytes()).hexdigest()
        command = [sys.executable, '-m', 'services.local_engine.exports', '--pack', str(pack_path),
                   '--title', self.title, '--evidence', self.ids[0]]
        review_path = self.root / 'review.json'
        preview = subprocess.run(command + ['--output', str(review_path)], capture_output=True)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        approval = json.loads(review_path.read_text(encoding="utf-8"))['review_sha256']
        target = self.root / 'report.docx'
        export_command = command + ['--format', 'docx', '--approve-review-sha', approval, '--output', str(target)]
        exported = subprocess.run(export_command, capture_output=True)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        self.assertTrue(target.read_bytes().startswith(b'PK'))
        original = target.read_bytes()
        repeated = subprocess.run(export_command, capture_output=True)
        self.assertNotEqual(repeated.returncode, 0)
        self.assertEqual(original, target.read_bytes())
        self.assertEqual(digest, hashlib.sha256(pack_path.read_bytes()).hexdigest())
        other = self.root / 'linked.docx'
        other.symlink_to(target)
        rejected = subprocess.run(command + ['--format', 'docx', '--approve-review-sha', approval, '--output', str(other)], capture_output=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertEqual(original, target.read_bytes())


if __name__ == '__main__':
    unittest.main()
