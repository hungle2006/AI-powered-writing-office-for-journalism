"""Assemble a preview directory without touching the published web assets."""
import json,shutil,sys
from pathlib import Path
src=Path(sys.argv[1]);optimized=Path(sys.argv[2]);out=Path(sys.argv[3]);public=out/'public'
shutil.copytree('web/vercel-office',out,dirs_exist_ok=True,ignore=shutil.ignore_patterns('public','__pycache__'))
shutil.copytree('web/vercel-office/public',public,dirs_exist_ok=True,ignore=shutil.ignore_patterns('characters','office.glb','vendor'))
shutil.copytree(optimized,public,dirs_exist_ok=True,ignore=shutil.ignore_patterns('*.glb','*-report.json'))
manifest=json.loads((src/'agents.json').read_text());manifest['office_asset']='room/office.gltf'
for e in manifest['agents']:e['asset']=e['asset'].replace('.glb','.gltf')
(public/'agents.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));shutil.copy2('web/office-v018/test_server.py',out/'test_server.py')
# Vendor Three.js and decoders for repeatable offline local QA and preview.
vendor=public/'vendor'/'three';shutil.copytree('node_modules/three/build',vendor/'build',dirs_exist_ok=True);shutil.copytree('node_modules/three/examples/jsm',vendor/'examples'/'jsm',dirs_exist_ok=True)
p=public/'index.html';p.write_text(p.read_text().replace('https://cdn.jsdelivr.net/npm/three@0.180.0/','./vendor/three/'))
for gltf in public.rglob('*.gltf'):gltf.write_text(json.dumps(json.loads(gltf.read_text()),separators=(',',':')))
print(out.resolve())
