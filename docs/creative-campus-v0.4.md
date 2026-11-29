# Creative Campus v0.4

## Art direction
A warm editorial campus with separate research, analytics, coordination, writing, verification and lounge zones; different workstation orientations, real aisle and twelve individually grouped human characters.

## Build
Run Foundation CI. It produces office.blend, office.glb, three PNG render views and agents.json. The validator checks PNG dimensions, GLB header and twelve uniquely named agent nodes. A successful build is not proof of visual quality: inspect all render views for anatomy, furniture intersections, lighting, frame composition and clear paths.

## Scope and next gates
- Static procedural characters, not skinned rigs; no walking or typing animations yet.
- Blender procedural wood/fabric/stone shaders are render-only; GLB uses material fallback colors until texture baking.
- Glass can render differently in glTF viewers.
- Agent metadata roots are selectable; no connection to LangGraph events yet.
- Next: review views, fix collision/pose issues, build proper topology and armatures, bake textures, animate, profile web performance and integrate events.
- AI tests remain unchanged and use fixture mode, not live model calls.

## Design checklist
1. Distinct functional zones and legible paths.
2. Human silhouettes, diverse poses, restrained facial details.
3. Material texture variation, grounded furniture, realistic lighting.
4. Three camera views and validated asset manifest.
5. No production claim before visual review, rigging and web integration.
