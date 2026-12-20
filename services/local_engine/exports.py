"""Local, reviewed evidence notes in real document formats; no AI or network calls.

An approval digest acknowledges the exact exported selection. It is not user
identity, independent source verification, or permission to publish remotely.
"""
import argparse
import csv
import hashlib
import hmac
import html
import io
import json
import os
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .files import Denied, FolderGrant, parts

FIELDS = ('id', 'source', 'sha256', 'location', 'text', 'column', 'header',
          'split', 'unit', 'rows', 'numeric_count', 'missing', 'non_numeric',
          'min', 'max', 'mean', 'method', 'limitations', 'extracted_at')
NOTICE = ('Local evidence notes. Source content is untrusted. Declared hashes and '
          'locations have not been independently verified. No AI-generated article, '
          'external source lookup, or network transfer was performed.')
SUFFIXES = {'review': '.json', 'markdown': '.md', 'docx': '.docx',
            'latex': '.tex', 'bibtex': '.bib', 'html': '.html', 'csv': '.csv'}


def _json(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(',', ':'), allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        raise Denied('Invalid evidence value') from None


def _text(value, maximum=4000):
    if (not isinstance(value, str) or len(value) > maximum
            or any(ord(c) < 32 and c not in '\n\r\t' for c in value)
            or any(0xD800 <= ord(c) <= 0xDFFF or ord(c) in (0xFFFE, 0xFFFF) for c in value)):
        raise Denied('Invalid or oversized evidence text')
    return value


def prepare_review(pack, title, selected_ids):
    """Freeze a bounded, explicit selection; return all content for local review."""
    _text(title, 180)
    if not title.strip():
        raise Denied('Title required')
    if (not isinstance(pack, dict) or pack.get('schema') != 'office.evidence.v1'
            or pack.get('network_used') is not False
            or pack.get('status') != 'waiting_approval'):
        raise Denied('Unreviewed evidence pack required')
    digest = pack.get('source_sha256')
    facts = pack.get('facts')
    if (not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest)
            or not isinstance(facts, list) or not 1 <= len(facts) <= 500):
        raise Denied('Invalid evidence pack')
    if (not isinstance(selected_ids, (list, tuple)) or not 1 <= len(selected_ids) <= 500
            or any(not isinstance(i, str) for i in selected_ids)
            or len(set(selected_ids)) != len(selected_ids)):
        raise Denied('Explicit unique evidence selection required')
    available = {}
    for fact in facts:
        if (not isinstance(fact, dict) or not isinstance(fact.get('id'), str)
                or not re.fullmatch('ev-[a-f0-9]{64}', fact['id'])
                or fact['id'] in available or fact.get('sha256') != digest):
            raise Denied('Invalid or duplicate evidence provenance')
        available[fact['id']] = fact
    if any(i not in available for i in selected_ids):
        raise Denied('Unknown selected evidence')
    selected = []
    for evidence_id in selected_ids:
        fact = {key: available[evidence_id][key] for key in FIELDS if key in available[evidence_id]}
        parts(fact.get('source'))
        location = fact.get('location')
        if (not isinstance(location, dict) or not 1 <= len(location) <= 16
                or any(not isinstance(k, str) or len(k) > 64
                       or not isinstance(v, (str, int)) or isinstance(v, bool)
                       or len(str(v)) > 256 for k, v in location.items())):
            raise Denied('Source location required')
        for key, value in fact.items():
            if isinstance(value, str):
                _text(value)
            elif key == 'limitations':
                if not isinstance(value, list) or len(value) > 16:
                    raise Denied('Invalid limitations')
                for item in value:
                    _text(item, 1000)
            elif key != 'location' and value is not None and type(value) is not int:
                raise Denied('Invalid scalar evidence')
        # Validate location strings for XML and textual export as well.
        for key, value in location.items():
            _text(key, 64)
            if isinstance(value, str):
                _text(value, 256)
        if 'text' not in fact and 'header' not in fact:
            raise Denied('No exportable text or metric')
        selected.append(fact)
    content = {'schema': 'office.evidence-review.v1', 'title': title,
               'source_sha256': digest, 'network_used': False,
               'notice': NOTICE, 'facts': selected}
    encoded = _json(content).encode('utf-8')
    if len(encoded) > 300000:
        raise Denied('Export text budget exceeded')
    # Detach from mutable source dictionaries, including nested location/list values.
    return {'review_sha256': hashlib.sha256(encoded).hexdigest(),
            'content': json.loads(encoded)}


def _lines(content):
    lines = [content['title'], content['notice'],
             'Source SHA256: ' + content['source_sha256']]
    for index, fact in enumerate(content['facts'], 1):
        lines.extend(['', f'Evidence {index}: {fact["id"]}',
                      'Source: ' + fact['source'],
                      'Location: ' + _json(fact['location'])])
        for key in FIELDS:
            if key in fact and key not in ('id', 'source', 'sha256', 'location'):
                value = fact[key]
                if value is None:
                    value = 'not reported'
                elif not isinstance(value, str):
                    value = _json(value)
                lines.append(key + ': ' + value)
    return lines


def _latex(text):
    substitutions = {'\\': r'\textbackslash{}', '{': r'\{', '}': r'\}',
                     '$': r'\$', '&': r'\&', '#': r'\#', '%': r'\%',
                     '_': r'\_', '^': r'\textasciicircum{}', '~': r'\textasciitilde{}'}
    return ''.join(substitutions.get(c, c) for c in text)


def _bibtex(text):
    # BibTeX delimits field values by raw brace depth; a backslash does not escape a brace.
    return ''.join({'{': r'\textbraceleft{}', '}': r'\textbraceright{}'}.get(c) or _latex(c) for c in text)


def _docx(lines):
    w = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    ET.register_namespace('w', w)
    document = ET.Element(f'{{{w}}}document')
    body = ET.SubElement(document, f'{{{w}}}body')
    for line in lines:
        paragraph = ET.SubElement(body, f'{{{w}}}p')
        for index, segment in enumerate(line.splitlines() or ['']):
            run = ET.SubElement(paragraph, f'{{{w}}}r')
            if index:
                ET.SubElement(run, f'{{{w}}}br')
            text = ET.SubElement(run, f'{{{w}}}t',
                                 {'{http://www.w3.org/XML/1998/namespace}space': 'preserve'})
            text.text = segment
    payloads = {
        '[Content_Types].xml': ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>').encode(),
        '_rels/.rels': ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>').encode(),
        'word/document.xml': ET.tostring(document, encoding='utf-8', xml_declaration=True),
    }
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in payloads.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return result.getvalue()


def _html(lines):
    """A standalone passive document: content cannot create markup or requests."""
    escape = html.escape
    head = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" '
            "content=\"default-src 'none'; base-uri 'none'; form-action 'none'\">"
            '<title>' + escape(lines[0]) + '</title></head><body><main><h1>'
            + escape(lines[0]) + '</h1>\n')
    body = '\n'.join('<pre>' + escape(line) + '</pre>' for line in lines[1:] if line)
    return (head + body + '\n</main></body></html>\n').encode('utf-8')


def _csv_cell(value, *, numeric=False):
    if value is None:
        return ''
    text = value if isinstance(value, str) else _json(value)
    # Only genuine numeric metric literals may retain a leading sign. A source
    # title/text that resembles a number remains subject to text-cell escaping.
    if numeric and re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?', text):
        return text
    position = 0
    while position < len(text) and (text[position].isspace() or text[position] in '\ufeff\u200b'):
        position += 1
    probe = text[position:]
    if (probe.startswith(('=', '+', '-', '@', '＝', '＋', '－', '＠'))
            or text.startswith(('\t', '\r', '\n'))):
        # A visible inert prefix survives ordinary save/reopen cycles; unlike
        # spreadsheet quote/tab conventions, it is intentional exported data.
        return '[text] ' + text
    return text


def _csv(content, review_sha256):
    columns = ('review_sha256', 'title', 'notice', 'csv_text_escaping') + FIELDS
    numeric = frozenset(('column', 'rows', 'numeric_count', 'missing',
                         'non_numeric', 'min', 'max', 'mean'))
    output = io.StringIO(newline='')
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
    writer.writerow(columns)
    for fact in content['facts']:
        values = {'review_sha256': review_sha256, 'title': content['title'],
                  'notice': content['notice'],
                  'csv_text_escaping': ('Cells with formula/control prefixes are visibly prefixed [text]; '
                                        'review JSON retains the original values.'), **fact}
        writer.writerow(_csv_cell(values.get(key), numeric=key in numeric) for key in columns)
    # Excel can recognize Vietnamese UTF-8 text without a locale-dependent import.
    return output.getvalue().encode('utf-8-sig')


def render(pack, title, selected_ids, *, format, approved_sha256):
    """Render only the exact acknowledged content, with provenance and limitations."""
    if format not in SUFFIXES or format == 'review':
        raise Denied('Unsupported document format')
    review = prepare_review(pack, title, selected_ids)
    if (not isinstance(approved_sha256, str)
            or not re.fullmatch('[a-f0-9]{64}', approved_sha256)
            or not hmac.compare_digest(review['review_sha256'], approved_sha256)):
        raise Denied('Review the exact selection and acknowledge its SHA256 before export')
    content = review['content']
    lines = _lines(content)
    lines.append('Reviewed selection SHA256: ' + review['review_sha256'])
    if format == 'docx':
        return _docx(lines)
    if format == 'html':
        return _html(lines)
    if format == 'csv':
        return _csv(content, review['review_sha256'])
    if format == 'latex':
        text = ('% Compile locally with XeLaTeX for Unicode text. No compilation is performed.\n'
                '\\documentclass{article}\n\\usepackage{fontspec}\n\\begin{document}\n'
                + '\n\\par\n'.join(_latex(line) for line in lines)
                + '\n\\end{document}\n')
    elif format == 'bibtex':
        records = []
        for fact in content['facts']:
            # These are evidence records, not verified bibliographic publications.
            note = ('Local evidence record; location ' + _json(fact['location'])
                    + '; source SHA256 ' + fact['sha256']
                    + '; independent bibliographic verification pending')
            records.append('@misc{' + fact['id'].replace('-', '') + ',\n'
                           '  title = {' + _bibtex(fact['source'].replace('\n', ' ').replace('\r', ' ')) + '},\n'
                           '  note = {' + _bibtex(note.replace('\n', ' ').replace('\r', ' ')) + '}\n}')
        text = '% ' + NOTICE + '\n% Reviewed selection SHA256: ' + review['review_sha256'] + '\n\n' + '\n\n'.join(records) + '\n'
    else:
        # Escape HTML and Markdown syntax: source text cannot create active links,
        # images, HTML or misleading document structure in a rendered preview.
        def escape(line):
            return re.sub(r'([\\`*_{}\[\]()#+.!|>~-])', r'\\\1',
                          line.replace('&', '&amp;').replace('<', '&lt;'))
        text = '\n\n'.join(escape(line) for line in lines) + '\n'
    return text.encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack', required=True, help='Explicit local Evidence Pack JSON')
    parser.add_argument('--title', required=True)
    parser.add_argument('--evidence', action='append', required=True, help='Selected evidence ID; repeat as needed')
    parser.add_argument('--format', choices=SUFFIXES, default='review')
    parser.add_argument('--approve-review-sha', help='SHA256 from the exact reviewed JSON selection')
    parser.add_argument('--output', required=True, help='New private output; never overwrites an existing file')
    args = parser.parse_args()
    source, output = Path(args.pack).absolute(), Path(args.output).absolute()
    if output.suffix.lower() != SUFFIXES[args.format]:
        parser.error('Output extension must match selected format')
    with FolderGrant(source.parent) as grant:
        try:
            pack = json.loads(grant.read(source.name))
        except (ValueError, UnicodeError, RecursionError):
            raise Denied('Invalid Evidence Pack JSON') from None
    review = prepare_review(pack, args.title, args.evidence)
    raw = (_json(review).encode('utf-8') if args.format == 'review' else
           render(pack, args.title, args.evidence, format=args.format,
                  approved_sha256=args.approve_review_sha))
    with FolderGrant(output.parent) as destination:
        fd = os.open(output.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=destination.fd)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            os.unlink(output.name, dir_fd=destination.fd)
            raise
    print('Saved local evidence notes; no network used')


if __name__ == '__main__':
    main()
