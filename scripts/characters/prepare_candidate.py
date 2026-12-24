"""Assemble a preview directory without touching the published web assets."""
import json,shutil,sys,subprocess,re
from pathlib import Path
src=Path(sys.argv[1]);optimized=Path(sys.argv[2]);out=Path(sys.argv[3]);public=out/'public'
shutil.copytree('web/vercel-office',out,dirs_exist_ok=True,ignore=shutil.ignore_patterns('public','__pycache__'))
shutil.copytree('web/vercel-office/public',public,dirs_exist_ok=True,ignore=shutil.ignore_patterns('characters','office.glb','vendor'))
shutil.copytree(optimized,public,dirs_exist_ok=True,ignore=shutil.ignore_patterns('*.glb','*-report.json'))
manifest=json.loads((src/'agents.json').read_text(encoding="utf-8"));manifest['office_asset']='room/office.gltf'
for e in manifest['agents']:e['asset']=e['asset'].replace('.glb','.gltf')
(public/'agents.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));shutil.copy2('web/office-v018/test_server.py',out/'test_server.py')
# Bundle only imported Three.js modules; keep the initial room usable offline.
shutil.rmtree(public/'vendor',ignore_errors=True)
subprocess.run(['node_modules/.bin/esbuild','web/vercel-office/public/app.mjs','--bundle','--format=esm','--target=es2022','--minify','--outfile='+str(public/'app.mjs')],check=True)
p=public/'index.html';p.write_text(re.sub(r'<script type="importmap">.*?</script>','',p.read_text(encoding="utf-8"),flags=re.S))
for gltf in public.rglob('*.gltf'):gltf.write_text(json.dumps(json.loads(gltf.read_text(encoding="utf-8")),separators=(',',':')))
print(out.resolve())
