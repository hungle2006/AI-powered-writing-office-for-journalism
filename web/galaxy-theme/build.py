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
for name in FILES+['index.html','ai-settings.html','cloud.html','agent.html','app.mjs','glassy-ui.mjs']:
 if not (BASELINE/name).exists():
  if (PUBLIC/name).exists():(BASELINE/name).write_bytes((PUBLIC/name).read_bytes())
  else:(BASELINE/name).write_bytes(urllib.request.urlopen('https://ai-writing-office.vercel.app/'+name,timeout=35).read())
theme=(ROOT/'galaxy.css').read_text()
# The application has several generations of high-specificity color rules.
# Enforce only visual properties; leave visibility and interaction rules intact.
def enforce_visuals(css):
 return re.sub(r'(?P<start>[{;]\s*)(?P<key>color|background(?:-color|-image|-size|-attachment)?|border(?:-color|-top(?:-color)?)?|box-shadow|text-shadow)\s*:(?P<value>[^;{}]+)(?=[;}])',
  lambda m:m['start']+m['key']+':'+m['value'].replace('!important','').strip()+'!important',css)
theme=enforce_visuals(theme)
for name in FILES:
 baseline=BASELINE/name
 extra=enforce_visuals((ROOT/'agent-polish.css').read_text()) if name=='agent.css' else ''
 (PUBLIC/name).write_text(baseline.read_text()+'\n'+theme+'\n'+extra+'\n'+enforce_visuals((ROOT/'aurora.css').read_text()))

# Patch only exact, version-checked scene presentation values in the existing bundle.
app=(BASELINE/'app.mjs').read_text()
marker='/* Galaxy Craft renderer patch 20261203 */'
if marker not in app:
 def replace_once(old,new):
  global app
  if app.count(old)!=1:raise RuntimeError('Renderer snapshot changed; review patch: '+old)
  app=app.replace(old,new)
 replace_once('En.background=new De("#e9e3d9")','En.background=null')
 replace_once('new Oo({antialias:!0,powerPreference:"high-performance"})','new Oo({antialias:!0,alpha:!0,powerPreference:"high-performance"})')
 replace_once('En.background.set(u?"#142137":"#e9e3d9")','et.setClearColor(u?"#0b1223":"#141d32",0)')
 replace_once('Math.max(22,23.5/Math.min(1,n.aspect)):20.4/Math.min(1,n.aspect/1.4)','Math.max(24,25.5/Math.min(1,n.aspect)):22.8/Math.min(1,n.aspect/1.4)')
 app+='\n'+marker+'\n'
(PUBLIC/'app.mjs').write_text(app)
polish=(ROOT/'studio-polish.mjs').read_text()
(PUBLIC/'glassy-ui.mjs').write_text((BASELINE/'glassy-ui.mjs').read_text().split('// Presentation-only refinements.')[0]+'\n'+polish)
(PUBLIC/'settings-studio.css').write_text(enforce_visuals((ROOT/'settings.css').read_text()+'\n'+(ROOT/'aurora.css').read_text()))
(PUBLIC/'settings-studio.mjs').write_text((ROOT/'settings.mjs').read_text())

# Read-only preview copies use the production modules and assets, with our CSS.
# Theme publication does not replace production HTML, modules or API handlers.
for name in ['index.html','ai-settings.html','cloud.html','agent.html']:
 baseline=BASELINE/name
 html=baseline.read_text()
 def url(m):
  value=m[2]
  if value.startswith(('#','http','data:','mailto:')):return m[0]
  path=value.removeprefix('./')
  if path in FILES+['app.mjs','glassy-ui.mjs','settings-studio.css','settings-studio.mjs']:return m[1]+'"/'+path+'"'
  if path in ['','index.html','ai-settings.html','cloud.html','agent.html']:return m[1]+'"/'+path+'"'
  return m[1]+'"https://ai-writing-office.vercel.app/'+path+'"'
 html=re.sub(r'(href=|src=)"([^"]*)"',url,html)
 (PUBLIC/name).write_text(html)
(PUBLIC/'ai-settings.html').write_text((ROOT/'settings.html').read_text())
# Visual-only workspace fixture; no sign-in, credentials, API requests or job submission.
fixture=(PUBLIC/'agent.html').read_text()
fixture=re.sub(r'<script[^>]*>.*?</script>','',fixture,flags=re.S)
fixture=fixture.replace('<body class="agent-studio">','<body class="agent-studio" data-agent-auth="ready">').replace('id="agent-workspace" hidden','id="agent-workspace"')
fixture=fixture.replace('Đang kiểm tra kết nối…','Bản xem giao diện · Dữ liệu mẫu').replace('id="refresh" type="button" hidden','id="refresh" type="button"')
fixture=fixture.replace('<div id="task-list" aria-label="Danh sách nhiệm vụ"></div>','<div id="task-list" aria-label="Danh sách nhiệm vụ"><p class="agent-muted">Chưa có nhiệm vụ.</p></div>')
fixture=fixture.replace('</body>','<script>document.querySelectorAll(".agent-pane-nav button").forEach(b=>b.onclick=()=>{document.getElementById("agent-workspace").dataset.pane=b.dataset.pane;document.querySelectorAll(".agent-pane-nav button").forEach(c=>c.setAttribute("aria-pressed",String(c===b)))})</script></body>')
(PUBLIC/'agent-workspace-preview.html').write_text(fixture)
(PUBLIC/'agent-mobile-preview.html').write_text('<!doctype html><html lang="vi"><meta charset="utf-8"><title>Agent Mobile QA</title><style>body{margin:20px;background:#090d20}iframe{width:390px;height:844px;border:1px solid #7185b1;border-radius:16px}</style><iframe title="Agent 390px" src="./agent-workspace-preview.html"></iframe></html>')
(PUBLIC/'mobile-preview.html').write_text('''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Galaxy Studio · Mobile QA</title><style>body{margin:0;background:#090d20;color:#dce6ff;font:16px system-ui;display:flex;gap:24px;padding:20px;align-items:flex-start}iframe{border:1px solid #7184af;border-radius:16px;width:390px;height:844px;flex:none}a{color:#71e6eb}</style><iframe title="Mobile 390px" src="/"></iframe><aside><p>Mobile · 390 × 844</p><p><a href="/ai-settings.html" target="phone">Cấu hình AI</a></p><p><a href="/cloud.html" target="phone">Cloud</a></p></aside><script>document.querySelector('iframe').name='phone'</script></html>''')
(ROOT/'vercel.json').write_text(json.dumps({'framework':None,'buildCommand':'','installCommand':'','outputDirectory':'public','headers':[{'source':'/(.*)','headers':[{'key':'Cache-Control','value':'public, max-age=0, must-revalidate'}]}],'rewrites':[{'source':'/'+path,'destination':'https://ai-writing-office.vercel.app/'+path} for path in ['style.css','agents.json','mirror-office.webp','office.glb','fonts/:path*','characters/:path*','details/:path*','room/:path*','textures/:path*']]},indent=2))
print(json.dumps({'files':len(list(PUBLIC.iterdir())),'theme_bytes':len(theme)}))
