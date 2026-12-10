"""Isolated PDF text/OCR worker; untrusted input is stdin only."""
import io
import json
import math
from pathlib import Path
import resource
import sys

def limit(which, value):
    _, hard = resource.getrlimit(which)
    if hard != resource.RLIM_INFINITY:
        value = min(value, hard)
    resource.setrlimit(which, (value, value))

def setup(mode, roots):
    limit(resource.RLIMIT_AS, (512 if mode == "ocr" else 384) * 1024 * 1024)
    limit(resource.RLIMIT_CPU, 24 if mode == "ocr" else 8)
    limit(resource.RLIMIT_CORE, 0)
    sys.path[:0] = roots
    if mode == "ocr":
        import pypdfium2
        from tesserocr import OEM, PSM, PyTessBaseAPI
        data = Path(__file__).with_name("ocr-data")
        return pypdfium2, PyTessBaseAPI(path=str(data), lang="vie", oem=OEM.LSTM_ONLY, psm=PSM.AUTO)
    from pypdf import PdfReader
    return PdfReader

def read_text(raw, Reader):
    pdf = Reader(io.BytesIO(raw), strict=True)
    if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 100:
        raise ValueError()
    pages, total = [], 0
    for i, page in enumerate(pdf.pages, 1):
        text = page.extract_text() or ""
        total += len(text)
        if total > 100000:
            raise ValueError()
        if text.strip():
            pages.append({"page":i, "text":text})
    return pages

def scan(raw, start, reader):
    pdfium, ocr = reader
    with ocr:
        pdf = pdfium.PdfDocument(raw)
        try:
            if not 1 <= start <= len(pdf) <= 100:
                raise ValueError()
            end = min(start + 4, len(pdf) + 1)
            pages = []
            for i in range(start, end):
                page = pdf[i-1]
                try:
                    w, h = page.get_size()
                    if not all(math.isfinite(x) and 1 <= x <= 14400 for x in (w, h)):
                        raise ValueError()
                    scale = min(3.0, 2200 / max(w, h))
                    bitmap = page.render(scale=scale, draw_annots=False, may_draw_forms=False)
                    try:
                        image = bitmap.to_pil()
                        try:
                            ocr.SetImage(image)
                            text = ocr.GetUTF8Text().strip()
                            confidence = ocr.MeanTextConf()
                            ocr.Clear()
                        finally:
                            image.close()
                    finally:
                        bitmap.close()
                    if text:
                        if len(text) > 10000:
                            raise ValueError()
                        pages.append({"page":i, "text":text, "confidence":confidence})
                finally:
                    page.close()
            return {"pages":pages, "total_pages":len(pdf), "first_page":start,
                    "last_page":end-1, "next_page":end if end <= len(pdf) else None}
        finally:
            pdf.close()

def main():
    mode, start, *roots = sys.argv[1:]
    if mode not in ("ocr", "text") or not roots:
        raise ValueError()
    try:
        reader = setup(mode, roots)
    except Exception:
        sys.exit(3)
    maximum = 2_000_000 if mode == "ocr" else 300_000
    raw = sys.stdin.buffer.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError()
    result = scan(raw, int(start), reader) if mode == "ocr" else read_text(raw, reader)
    if not (result["pages"] if mode == "ocr" else result):
        raise ValueError()
    sys.stdout.write(json.dumps(result, ensure_ascii=True))

if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(2)
