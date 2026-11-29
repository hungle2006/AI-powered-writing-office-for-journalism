import json, struct, sys
from pathlib import Path
root=Path(sys.argv[1])
for name in ("office.blend","office.glb","office.png","character-detail.png","meeting-detail.png","agents.json"):
    assert (root/name).stat().st_size>100,name
with (root/"office.glb").open("rb") as f:
    magic,version,length=struct.unpack("<4sII",f.read(12))
    assert magic==b"glTF" and version==2 and length==(root/"office.glb").stat().st_size
    size,kind=struct.unpack("<I4s",f.read(8))
    assert kind==b"JSON"
    gltf=json.loads(f.read(size))
    assert len(gltf.get("meshes",[]))>=100
names={n.get("name") for n in gltf["nodes"]}
manifest=json.loads((root/"agents.json").read_text())
assert len(manifest["agents"])==12
assert len({a["id"] for a in manifest["agents"]})==12
assert all(a["node"] in names for a in manifest["agents"])
for name,width,height in [("office.png",1600,1200),("character-detail.png",1200,900),("meeting-detail.png",1200,900)]:
    with (root/name).open("rb") as f:
        assert f.read(8)==b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">I4sII",f.read(16))==(13,b"IHDR",width,height)
print("PASS: three render files, glTF and twelve agent roots")
