import json
import struct
import sys
from pathlib import Path
root=Path(sys.argv[1])
for name in ("office.blend","office.glb","office.png"):
    assert (root/name).stat().st_size>100, name
with (root/"office.glb").open("rb") as f:
    magic,version,length=struct.unpack("<4sII",f.read(12))
    assert magic==b"glTF" and version==2 and length==(root/"office.glb").stat().st_size
    size,kind=struct.unpack("<I4s",f.read(8))
    assert kind==b"JSON"
    gltf=json.loads(f.read(size))
    assert len(gltf.get("meshes",[]))>=10
with (root/"office.png").open("rb") as f:
    assert f.read(8)==b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">I4sII",f.read(16))==(13,b"IHDR",1440,1080)
with (root/"character-detail.png").open("rb") as f:
    assert f.read(8)==b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">I4sII",f.read(16))==(13,b"IHDR",1200,900)
print("PASS: both rendered images and GLB smoke checks")
