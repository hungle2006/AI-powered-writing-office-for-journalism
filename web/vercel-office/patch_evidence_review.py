from pathlib import Path
p=Path("public/hybrid.html")
s=p.read_text(encoding="utf-8")
assert "</main>" in s and "connect-src 'none'" in s
if 'href="./evidence-review.html"' not in s:
 s=s.replace("</main>",'<p class="muted"><a href="./evidence-review.html">Mở Biên tập bằng chứng từ Local Engine</a></p></main>',1)
p.write_text(s,encoding="utf-8")
print("Evidence review link added; local-only CSP retained")
