"""Generate local frontend and icon assets from committed sources only."""
from pathlib import Path
import shutil,struct,zlib
root=Path(__file__).resolve().parent
out=root/"dist";out.mkdir(exist_ok=True)
for name in ("index.html","desktop.mjs","desktop.css","research-core.mjs","research-parsers.mjs","research.mjs"):shutil.copyfile(root/"ui"/name,out/name)
web=root.parent/"web/vercel-office/public"
for name in ("evidence-review-core.mjs","hybrid-core.mjs"):shutil.copyfile(web/name,out/name)
# Bundle pinned PDF.js locally, no CDN at runtime.
pdf=root/"node_modules/pdfjs-dist"
vendor=out/"vendor";vendor.mkdir(exist_ok=True)
for name in ("pdf.mjs","pdf.worker.mjs"):shutil.copyfile(pdf/"legacy/build"/name,vendor/name)
shutil.copyfile(pdf/"LICENSE",vendor/"PDFJS-LICENSE.txt")
# Original simple geometric brand mark, no external icon assets.
n=32
pixels=bytearray()
for y in range(n):
 for x in range(n):
  mark=(7<=x<=24 and (8<=y<=10 or 21<=y<=23)) or (7<=x<=9 and 8<=y<=23) or (22<=x<=24 and 8<=y<=23) or (15<=x<=17 and 9<=y<=22)
  pixels.extend((255,155,126,255) if mark else (23,34,56,255))
def chunk(tag,data):return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",n,n,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(b"\0"+pixels[y*n*4:(y+1)*n*4] for y in range(n))))+chunk(b"IEND",b"")
icons=root/"src-tauri/icons";icons.mkdir(exist_ok=True)
(icons/"icon.png").write_bytes(png)
# Uncompressed BMP icon for Windows resource compiler.
bgra=bytearray()
for y in range(n-1,-1,-1):
 for x in range(n):
  r,g,b,a=pixels[(y*n+x)*4:(y*n+x+1)*4];bgra.extend((b,g,r,a))
image=struct.pack("<IiiHHIIiiII",40,n,n*2,1,32,0,len(bgra),0,0,0,0)+bgra+b"\0"*(n*4)
(icons/"icon.ico").write_bytes(struct.pack("<HHHBBBBHHII",0,1,1,n,n,0,0,1,32,len(image),22)+image)
print("Prepared local desktop frontend and Windows icon")
