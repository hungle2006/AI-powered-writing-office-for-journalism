"""Bounded PDF text extraction and plain draft exports."""
import base64,binascii,hashlib,io,json,os,subprocess,sys,zipfile,re,unicodedata
from datetime import datetime, timezone
from importlib.util import find_spec
from pathlib import Path
from xml.sax.saxutils import escape
from scientific_runtime import require,EngineProblem
PDF_OCR_LIMIT = 2_000_000

def extract_pdf(encoded, *, ocr=False, page_start=1):
    require(type(ocr) is bool and type(page_start) is int and
            (1 <= page_start <= 100 if ocr else page_start == 1), "Invalid PDF mode or start page")
    limit = PDF_OCR_LIMIT if ocr else 300_000
    require(isinstance(encoded,str) and 1 <= len(encoded) <= 4*((limit+2)//3),
            "PDF scan limit: 2 MB" if ocr else "PDF upload limit: 300 KB")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise EngineProblem(400, "Invalid PDF encoding") from None
    require(raw.startswith(b"%PDF-") and len(raw) <= limit, "Invalid PDF")
    if os.name != "posix":
        raise EngineProblem(503, "PDF extraction requires POSIX limits")
    worker = Path(__file__).with_name("scientific_pdf_worker.py")
    names = ("pypdfium2", "pypdfium2_raw", "tesserocr", "PIL") if ocr else ("pypdf",)
    dependencies = [find_spec(name) for name in names]
    if not worker.is_file() or any(dep is None or not dep.origin for dep in dependencies):
        print("scientific_pdf: dependency_unavailable", file=sys.stderr)
        raise EngineProblem(503, "PDF parser temporarily unavailable")
    # Mount only installed package directories in the isolated interpreter.
    roots = list(dict.fromkeys(str(Path(dep.origin).resolve().parent.parent) for dep in dependencies))
    rejected = ("OCR không đọc được chữ trong các trang đã chọn, hoặc vượt giới hạn xử lý"
                if ocr else "PDF unreadable or exceeds parser budget; no OCR")
    try:
        p = subprocess.run(
            [sys.executable, "-I", "-B", str(worker), "ocr" if ocr else "text", str(page_start), *roots],
            input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30 if ocr else 15,
            env={"PATH":os.defpath,"LANG":"C.UTF-8","OMP_THREAD_LIMIT":"1"}, check=False,
        )
    except OSError:
        print("scientific_pdf: worker_start_failed", file=sys.stderr)
        raise EngineProblem(503, "PDF parser temporarily unavailable") from None
    except subprocess.TimeoutExpired:
        raise EngineProblem(422, rejected) from None
    if p.returncode == 3:
        print("scientific_pdf: child_setup_failed", file=sys.stderr)
        raise EngineProblem(503, "PDF parser temporarily unavailable")
    try:
        if p.returncode or len(p.stdout) > 500_000:
            raise ValueError()
        data = json.loads(p.stdout)
        pages = data["pages"] if ocr else data
        if not isinstance(pages, list) or not ((0 <= len(pages) <= 4) if ocr else (1 <= len(pages) <= 100)):
            raise ValueError()
        if any(not isinstance(x,dict) or type(x.get("page")) is not int or not 1 <= x["page"] <= 100
               or not isinstance(x.get("text"),str) for x in pages):
            raise ValueError()
        if sum(len(x["text"]) for x in pages) > 100_000:
            raise ValueError()
        if ocr:
            total, first, last, next_page = (data[k] for k in ("total_pages","first_page","last_page","next_page"))
            if (any(type(x) is not int for x in (total, first, last))
                    or first != page_start or not first <= last <= total <= 100
                    or last != min(first+3,total) or next_page != (last+1 if last<total else None)
                    or any(not first <= x["page"] <= last or type(x.get("confidence")) is not int
                           or not 0 <= x["confidence"] <= 100 for x in pages)):
                raise ValueError()
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise EngineProblem(422, rejected) from None
    result = {"pages":pages, "source_sha256":hashlib.sha256(raw).hexdigest(),
              "limitation":"Extracted page text, not verified claims; no OCR or table reconstruction. Not automatically persisted."}
    if ocr:
        result.update(total_pages=total, first_page=first, last_page=last, next_page=next_page,
                      extraction_method="ocr", language="vie",
                      limitation="OCR candidates: compare against the image, especially digits and Vietnamese accents. Confidence is not an accuracy estimate. No table reconstruction or automatic save.")
    return result
def _docx_paragraphs(draft):
    # Only CR and LF are paragraph boundaries. splitlines() also consumes
    # Unicode separators that belong to the original manuscript text.
    text_open = '<w:t xml:space="preserve">'
    return ''.join(
        '<w:p><w:r>' + text_open
        + escape(line).replace('\t', '</w:t><w:tab/>' + text_open)
        + '</w:t></w:r></w:p>'
        for line in draft.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    )


def _write_docx_part(archive, name, xml):
    # ZIP metadata is not document provenance. Keep repeated exports of the
    # exact draft reproducible instead of incorporating the server clock.
    part = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    part.create_system = 3
    archive.writestr(part, xml, compress_type=zipfile.ZIP_DEFLATED)


def export_draft(draft,fmt):
    require(fmt in ("docx","latex","html","pdf"),"Unsupported export format")
    require(not any(ord(c)<32 and c not in "\n\r\t" or 0xd800<=ord(c)<=0xdfff or ord(c) in (0xfffe,0xffff) for c in draft),"Unsupported document characters")
    if fmt=="pdf":
        require(len(draft)<=50000,"PDF text exceeds 50,000 characters")
        from fpdf import FPDF
        from fontTools.ttLib import TTFont
        font=Path(__file__).with_name("public")/"fonts"/"studio-sans-400.woff2"
        if not font.is_file():raise EngineProblem(503,"PDF font unavailable; use HTML")
        normalized=unicodedata.normalize("NFC",draft).replace("\t","    ").replace("\r\n","\n").replace("\r","\n")
        try:
            with TTFont(font) as f:
                cmap=f.getBestCmap()
                require(all(c=="\n" or ord(c) in cmap for c in normalized),"PDF font does not cover manuscript characters; use HTML or DOCX")
            pdf=FPDF(format="A4");pdf.set_margins(20,20,20);pdf.set_auto_page_break(True,margin=20)
            pdf.set_title("Scientific manuscript draft")
            # fpdf2 derives the trailer ID from the creation date. Like DOCX ZIP
            # timestamps, this fixed metadata is not manuscript provenance.
            pdf.set_creation_date(datetime(1980, 1, 1, tzinfo=timezone.utc))
            pdf.set_subject("Reproducible draft; fixed PDF timestamp is not the export date.")
            pdf.add_page();pdf.add_font("OfficeSans",fname=str(font));pdf.set_font("OfficeSans",size=11)
            for line in normalized.split("\n"):
                heading=re.match(r"^(#{1,6})\s+(.+)$",line)
                pdf.set_font("OfficeSans",size=15 if heading and len(heading[1])==1 else 12 if heading else 11)
                pdf.multi_cell(0,6,heading[2] if heading else line or " ",new_x="LMARGIN",new_y="NEXT")
                if pdf.page_no()>150:raise EngineProblem(422,"PDF page budget exceeded")
            raw=bytes(pdf.output());name="manuscript-draft.pdf";mime="application/pdf"
        except EngineProblem:raise
        except (OSError,ValueError,RuntimeError):raise EngineProblem(422,"PDF rendering failed; use HTML or DOCX") from None
    elif fmt=="latex":
        mapping={"\\":r"\textbackslash{}", "{":r"\{","}":r"\}","$":r"\$","&":r"\&","#":r"\#","%":r"\%","_":r"\_","^":r"\textasciicircum{}","~":r"\textasciitilde{}"}
        # TeX folds a single newline into a space. Emit explicit paragraph
        # boundaries and blank-line spacing, without interpreting Markdown.
        lines = draft.replace("\r\n", "\n").replace("\r", "\n").removesuffix("\n").split("\n")
        def plain_line(line):
            if not line.strip():
                return r"\vspace{\baselineskip}"
            escaped = "".join(mapping.get(c, c) for c in line.replace("\t", "    "))
            # TeX collapses whitespace, which removes indentation and can
            # flatten field separators in preformatted manuscript lines.
            spaced = re.sub(r"^ +| {2,}",
                            lambda m: rf"\hspace*{{{len(m[0])}\fontdimen2\font}}",
                            escaped)
            return spaced + r"\par"

        body = "\n".join(map(plain_line, lines))
        # Clear fontspec's TeX punctuation mapping without changing the
        # default typeface. A DOI's "--" and literal quotes are source text.
        raw = ("\\documentclass{article}\n\\usepackage{fontspec}\n"
               "\\defaultfontfeatures[\\rmfamily]{}\n\\setmainfont{Latin Modern Roman}\n"
               "\\setlength{\\parindent}{0pt}\n\\begin{document}\n"
               + body + "\n\\end{document}\n").encode()
        name="manuscript-draft.tex";mime="application/x-tex"
    elif fmt=="html":
        raw=('<!doctype html><html lang="vi"><meta charset="utf-8"><title>Manuscript draft</title><style>body{font:12pt Georgia,serif;margin:2cm}article{white-space:pre-wrap;overflow-wrap:anywhere}</style><article>'+escape(draft)+'</article></html>').encode()
        name="manuscript-draft.html";mime="text/html"
    else:
        content=_docx_paragraphs(draft)
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w") as z:
            _write_docx_part(z,"[Content_Types].xml",'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
            _write_docx_part(z,"_rels/.rels",'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
            _write_docx_part(z,"word/document.xml",'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+content+'<w:sectPr/></w:body></w:document>')
        raw=out.getvalue();name="manuscript-draft.docx";mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return {"format":fmt,"filename":name,"mime":mime,"content_base64":base64.b64encode(raw).decode("ascii"),"sha256":hashlib.sha256(raw).hexdigest(),"limitation":"Draft export; basic headings in PDF only. No journal-specific layout, scientific approval or submission."}
