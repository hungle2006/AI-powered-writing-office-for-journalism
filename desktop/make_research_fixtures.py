"""Synthetic fixtures; no real personal files."""
from pathlib import Path
import zipfile
root=Path(__file__).resolve().parent/"fixtures"/"Research"
root.mkdir(parents=True,exist_ok=True)
(root/"nested").mkdir(exist_ok=True)
(root/"nested"/"notes.txt").write_text("Độ chính xác YOLO 92 phần trăm. Từ khóa textonlytest.",encoding="utf-8")
(root/"credentials.json").write_text('{"test":"secretsentinel"}', encoding="utf-8")
(root/"irrelevant.txt").write_text("Business accounting unrelated",encoding="utf-8")
with zipfile.ZipFile(root/"paper.docx","w",compression=zipfile.ZIP_DEFLATED) as z:
 z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Wordunique precision research</w:t></w:r></w:p></w:body></w:document>')
with zipfile.ZipFile(root/"metrics.xlsx","w",compression=zipfile.ZIP_DEFLATED) as z:
 z.writestr("xl/worksheets/sheet1.xml",'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Excelunique accuracy</t></is></c><c r="B1"><v>92</v></c><c r="C1"><f>1+1</f><v>999999</v></c></row></sheetData></worksheet>')
with zipfile.ZipFile(root/"malicious.docx","w") as z:z.writestr("word/document.xml",'<!DOCTYPE x [<!ENTITY a "malicioussentinel">]><x>&a;</x>')
# Minimal valid one-page text PDF. Xref offsets calculated from bytes.
s=b"BT /F1 14 Tf 30 120 Td (Pdfunique validation evidence) Tj ET"
objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",b"<< /Length "+str(len(s)).encode()+b" >>\nstream\n"+s+b"\nendstream"]
data=bytearray(b"%PDF-1.4\n");offsets=[]
for i,obj in enumerate(objects,1):
 offsets.append(len(data));data.extend(str(i).encode()+b" 0 obj\n"+obj+b"\nendobj\n")
xref=len(data);data.extend(b"xref\n0 6\n0000000000 65535 f \n")
for x in offsets:data.extend(("%010d 00000 n \n"%x).encode())
data.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"+str(xref).encode()+b"\n%%EOF\n")
(root/"study.pdf").write_bytes(data)
