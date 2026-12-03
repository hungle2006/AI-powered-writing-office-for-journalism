from pathlib import Path
p=Path("public/cloud.html")
s=p.read_text(encoding="utf-8")
assert "</main>" in s
if 'href="./devices.html"' not in s:
 s=s.replace("</main>",'<p class="hybrid-device-link"><a href="./devices.html">Quản lý thiết bị Hybrid</a></p></main>',1)
p.write_text(s,encoding="utf-8")
print("Device management page linked from existing Cloud workspace")
