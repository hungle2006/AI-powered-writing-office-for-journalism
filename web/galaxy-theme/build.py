"""Build only assets and the settings page used by the production application."""
from pathlib import Path
import json,re,urllib.request
from workspace_css import flatten_workspace_css

ROOT=Path(__file__).resolve().parent
PUBLIC=ROOT/'public'
BASELINE=ROOT/'baseline'
BASELINE.mkdir(exist_ok=True)
PUBLIC.mkdir(exist_ok=True)
FILES=['glassy-studio.css','cloud-workspace.css','agent.css']
SOURCES=FILES+['app.mjs','glassy-ui.mjs']
ARTIFACTS=set(FILES+['app.mjs','glassy-ui.mjs','settings-studio.css','settings-studio.mjs','ai-settings.html'])
def snapshot_input(name):
 local = PUBLIC / name.split('?', 1)[0]
 if local.exists():
  return local.read_bytes()
 with urllib.request.urlopen('https://ai-writing-office.vercel.app/'+name,timeout=35) as response:
  return response.read()

for name in SOURCES:
 if not (BASELINE/name).exists():
  source = snapshot_input(name)
  (BASELINE/name).write_bytes(flatten_workspace_css(name, source, snapshot_input))
theme=(ROOT/'galaxy.css').read_text(encoding="utf-8")
# The application has several generations of high-specificity color rules.
# Enforce only visual properties; leave visibility and interaction rules intact.
def enforce_visuals(css):
 return re.sub(r'(?P<start>[{;]\s*)(?P<key>color|background(?:-color|-image|-size|-attachment)?|border(?:-color|-top(?:-color)?)?|box-shadow|text-shadow)\s*:(?P<value>[^;{}]+)(?=[;}])',
  lambda m:m['start']+m['key']+':'+m['value'].replace('!important','').strip()+'!important',css)
theme=enforce_visuals(theme)
contrast=(ROOT/'editorial-contrast.css').read_text(encoding="utf-8")
for name in FILES:
 baseline=BASELINE/name
 extra=enforce_visuals((ROOT/'agent-polish.css').read_text(encoding="utf-8")) if name=='agent.css' else ''
 (PUBLIC/name).write_text(baseline.read_text(encoding="utf-8")+'\n'+theme+'\n'+extra+'\n'+enforce_visuals((ROOT/'aurora.css').read_text(encoding="utf-8"))+'\n'+contrast)

# Patch only exact, version-checked scene presentation values in the existing bundle.
app=(BASELINE/'app.mjs').read_text(encoding="utf-8")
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
(PUBLIC/'app.mjs').write_text(app, encoding="utf-8")
polish=(ROOT/'studio-polish.mjs').read_text(encoding="utf-8")
(PUBLIC/'glassy-ui.mjs').write_text((BASELINE/'glassy-ui.mjs').read_text(encoding="utf-8").split('// Presentation-only refinements.')[0]+'\n'+polish)
(PUBLIC/'settings-studio.css').write_text(enforce_visuals((ROOT/'settings.css').read_text(encoding="utf-8")+'\n'+(ROOT/'aurora.css').read_text(encoding="utf-8"))+'\n'+contrast)
(PUBLIC/'settings-studio.mjs').write_text((ROOT/'settings.mjs').read_text(encoding="utf-8"))

(PUBLIC/'ai-settings.html').write_text((ROOT/'settings.html').read_text(encoding="utf-8"))
# Prune generated preview pages and snapshots no longer required by production.
removed=[]
for path in PUBLIC.iterdir():
 if path.is_file() and path.name not in ARTIFACTS:
  removed.append(path.name);path.unlink()
for path in BASELINE.iterdir():
 if path.is_file() and path.name not in SOURCES:path.unlink()
(ROOT/'vercel.json').write_text(json.dumps({'framework':None,'buildCommand':'','installCommand':'','outputDirectory':'public','headers':[{'source':'/(.*)','headers':[{'key':'Cache-Control','value':'public, max-age=0, must-revalidate'}]}],'git':{'deploymentEnabled':False}},indent=2))
if set(p.name for p in PUBLIC.iterdir())!=ARTIFACTS:raise RuntimeError('Unexpected production output')
print(json.dumps({'removed':sorted(removed)}))
print(json.dumps({'files':len(list(PUBLIC.iterdir())),'theme_bytes':len(theme)}))
