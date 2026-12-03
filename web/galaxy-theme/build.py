"""Build the visual release from exact public production stylesheets.

The application and API deployment stay pinned. A single Vercel project route
switches these four stylesheets and can restore the entire theme in one step.
"""
from pathlib import Path
import json,re,urllib.request

ROOT=Path(__file__).resolve().parent
PUBLIC=ROOT/'public'
BASELINE=ROOT/'baseline'
BASELINE.mkdir(exist_ok=True)
PUBLIC.mkdir(exist_ok=True)
FILES=['glassy-studio.css','ai-settings-glassy.css','cloud-workspace.css','agent.css']
for name in FILES+['index.html','ai-settings.html','cloud.html','agent.html']:
 if not (BASELINE/name).exists():
  if (PUBLIC/name).exists():(BASELINE/name).write_bytes((PUBLIC/name).read_bytes())
  else:(BASELINE/name).write_bytes(urllib.request.urlopen('https://ai-writing-office.vercel.app/'+name,timeout=35).read())
theme=(ROOT/'galaxy.css').read_text()
# The application has several generations of high-specificity color rules.
# Enforce only visual properties; leave visibility and interaction rules intact.
theme=re.sub(r'(?P<start>[{;]\s*)(?P<key>color|background(?:-color|-image|-size|-attachment)?|border(?:-color|-top(?:-color)?)?|box-shadow|text-shadow)\s*:(?P<value>[^;{}]+)(?=[;}])',
 lambda m:m['start']+m['key']+':'+m['value'].replace('!important','').strip()+'!important',theme)
for name in FILES:
 baseline=BASELINE/name
 (PUBLIC/name).write_text(baseline.read_text()+'\n'+theme)

# Read-only preview copies use the production modules and assets, with our CSS.
# Theme publication does not replace production HTML, modules or API handlers.
for name in ['index.html','ai-settings.html','cloud.html','agent.html']:
 baseline=BASELINE/name
 html=baseline.read_text()
 def url(m):
  value=m[2]
  if value.startswith(('#','http','data:','mailto:')):return m[0]
  path=value.removeprefix('./')
  if path in FILES:return m[1]+'"/'+path+'"'
  if path in ['','index.html','ai-settings.html','cloud.html','agent.html']:return m[1]+'"/'+path+'"'
  return m[1]+'"https://ai-writing-office.vercel.app/'+path+'"'
 html=re.sub(r'(href=|src=)"([^"]*)"',url,html)
 (PUBLIC/name).write_text(html)
(PUBLIC/'mobile-preview.html').write_text('''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Galaxy Studio · Mobile QA</title><style>body{margin:0;background:#090d20;color:#dce6ff;font:16px system-ui;display:flex;gap:24px;padding:20px;align-items:flex-start}iframe{border:1px solid #7184af;border-radius:16px;width:390px;height:844px;flex:none}a{color:#71e6eb}</style><iframe title="Mobile 390px" src="/"></iframe><aside><p>Mobile · 390 × 844</p><p><a href="/ai-settings.html" target="phone">Cấu hình AI</a></p><p><a href="/cloud.html" target="phone">Cloud</a></p></aside><script>document.querySelector('iframe').name='phone'</script></html>''')
(ROOT/'vercel.json').write_text(json.dumps({'framework':None,'buildCommand':'','installCommand':'','outputDirectory':'public','headers':[{'source':'/(.*)','headers':[{'key':'Cache-Control','value':'public, max-age=0, must-revalidate'}]}]},indent=2))
print(json.dumps({'files':len(list(PUBLIC.iterdir())),'theme_bytes':len(theme)}))
