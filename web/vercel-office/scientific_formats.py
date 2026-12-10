"""Bounded PDF text extraction and plain draft exports."""
import base64,binascii,hashlib,io,json,os,subprocess,sys,zipfile,re,unicodedata
from importlib.util import find_spec
from pathlib import Path
from xml.sax.saxutils import escape
from scientific_runtime import require,EngineProblem
def extract_pdf(encoded):
    require(isinstance(encoded,str) and 1<=len(encoded)<=400000,"PDF upload limit: 300 KB")
    try:raw=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error):raise EngineProblem(400,"Invalid PDF encoding") from None
    require(raw.startswith(b"%PDF-") and len(raw)<=300000,"Invalid PDF")
    if os.name!="posix":raise EngineProblem(503,"PDF extraction requires POSIX limits")
    # The isolated child does not inherit the hosting runtime's Python search path.
    # Forward only the directory of the pinned server dependency, never request data.
    worker = Path(__file__).with_name("scientific_pdf_worker.py")
    dependency = find_spec("pypdf")
    if not worker.is_file() or dependency is None or not dependency.origin:
        print("scientific_pdf: dependency_unavailable", file=sys.stderr)
        raise EngineProblem(503, "PDF parser temporarily unavailable")
    dependency_root = Path(dependency.origin).resolve().parent.parent
    try:
        p = subprocess.run(
            [sys.executable, "-I", "-B", str(worker), str(dependency_root)],
            input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15,
            env={"PATH":os.defpath,"LANG":"C.UTF-8"}, check=False,
        )
    except OSError:
        print("scientific_pdf: worker_start_failed", file=sys.stderr)
        raise EngineProblem(503, "PDF parser temporarily unavailable") from None
    except subprocess.TimeoutExpired:
        raise EngineProblem(422, "PDF unreadable or exceeds parser budget; no OCR") from None
    if p.returncode == 3:
        print("scientific_pdf: child_setup_failed", file=sys.stderr)
        raise EngineProblem(503, "PDF parser temporarily unavailable")
    try:
        if p.returncode or len(p.stdout)>500000:raise ValueError()
        pages=json.loads(p.stdout)
        if not isinstance(pages,list) or not 1<=len(pages)<=100:raise ValueError()
        if any(not isinstance(x,dict) or type(x.get("page")) is not int or not 1<=x["page"]<=100 or not isinstance(x.get("text"),str) for x in pages):raise ValueError()
        if sum(len(x["text"]) for x in pages)>100000:raise ValueError()
    except (ValueError,UnicodeError,OSError,subprocess.TimeoutExpired):raise EngineProblem(422,"PDF unreadable or exceeds parser budget; no OCR") from None
    return {"pages":pages,"source_sha256":hashlib.sha256(raw).hexdigest(),"limitation":"Extracted page text, not verified claims; no OCR or table reconstruction. Not automatically persisted."}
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
            pdf.set_title("Scientific manuscript draft");pdf.add_page();pdf.add_font("OfficeSans",fname=str(font));pdf.set_font("OfficeSans",size=11)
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
        raw=("\\documentclass{article}\n\\usepackage{fontspec}\n\\begin{document}\n"+"".join(mapping.get(c,c) for c in draft)+"\n\\end{document}\n").encode()
        name="manuscript-draft.tex";mime="application/x-tex"
    elif fmt=="html":
        raw=('<!doctype html><html lang="vi"><meta charset="utf-8"><title>Manuscript draft</title><style>body{font:12pt Georgia,serif;margin:2cm}article{white-space:pre-wrap;overflow-wrap:anywhere}</style><article>'+escape(draft)+'</article></html>').encode()
        name="manuscript-draft.html";mime="text/html"
    else:
        content=''.join('<w:p><w:r><w:t xml:space="preserve">'+escape(line)+'</w:t></w:r></w:p>' for line in draft.splitlines())
        out=io.BytesIO()
        with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml",'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
            z.writestr("_rels/.rels",'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
            z.writestr("word/document.xml",'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+content+'<w:sectPr/></w:body></w:document>')
        raw=out.getvalue();name="manuscript-draft.docx";mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return {"format":fmt,"filename":name,"mime":mime,"content_base64":base64.b64encode(raw).decode("ascii"),"sha256":hashlib.sha256(raw).hexdigest(),"limitation":"Draft export; basic headings in PDF only. No journal-specific layout, scientific approval or submission."}
