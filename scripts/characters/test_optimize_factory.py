"""Regression for legal glTF implicit-zero and sparse accessors (no Blender required)."""
import io,json,struct,tempfile,unittest
from pathlib import Path
from PIL import Image
from optimize_factory import geometry_views,extract_views,main,load
class TestSparse(unittest.TestCase):
    def test_references(self):
        d={"accessors":[{"count":3},{"bufferView":2,"count":3},{"count":3,"sparse":{"count":1,"indices":{"bufferView":4},"values":{"bufferView":5}}}]}
        self.assertEqual(geometry_views(d),{2,4,5})
    def test_bad_sparse(self):
        with self.assertRaises(ValueError):
            geometry_views({"accessors":[{"count":1,"sparse":{"count":2,"indices":{"bufferView":0},"values":{"bufferView":1}}}]})
    def test_actual_roundtrip(self):
        b=bytearray();views=[]
        def add(chunk):
            b.extend(b"\0"*((-len(b))%4));i=len(views);views.append({"buffer":0,"byteOffset":len(b),"byteLength":len(chunk)});b.extend(chunk);return i
        # POSITION: implicit zeros with three sparse XYZ overrides; WEIGHTS and JOINTS explicit.
        si=add(bytes([0,1,2]));sv=add(struct.pack("<9f",0,0,0,1,0,0,0,1,0));ji=add(bytes(12));we=add(struct.pack("<12f",*([1,0,0,0]*3)));ind=add(struct.pack("<3H",0,1,2))
        rgba=Image.new("RGBA",(8,8),(100,80,50,128));buf=io.BytesIO();rgba.save(buf,format="PNG");im=add(buf.getvalue())
        accessors=[
          {"componentType":5126,"count":3,"type":"VEC3","min":[0,0,0],"max":[1,1,0],"sparse":{"count":3,"indices":{"bufferView":si,"componentType":5121},"values":{"bufferView":sv}}},
          {"componentType":5121,"count":3,"type":"VEC4","bufferView":ji},
          {"componentType":5126,"count":3,"type":"VEC4","bufferView":we},
          {"componentType":5123,"count":3,"type":"SCALAR","bufferView":ind},
          {"componentType":5126,"count":3,"type":"VEC3"}]
        b.extend(b"\0"*((-len(b))%4))
        d={"asset":{"version":"2.0"},"buffers":[{"byteLength":len(b)}],"bufferViews":views,"accessors":accessors,"images":[{"bufferView":im,"mimeType":"image/png"}],"textures":[{"source":0}],"materials":[{"pbrMetallicRoughness":{"baseColorTexture":{"index":0}},"alphaMode":"BLEND"}],"nodes":[{"mesh":0,"skin":0}]+[{"name":"joint"+str(i)} for i in range(10)],"skins":[{"joints":list(range(1,11))}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"JOINTS_0":1,"WEIGHTS_0":2},"indices":3,"material":0}]}]}
        j=json.dumps(d).encode();j+=b" "*((-len(j))%4)
        raw=struct.pack("<4sII",b"glTF",2,28+len(j)+len(b))+struct.pack("<I4s",len(j),b"JSON")+j+struct.pack("<I4s",len(b),b"BIN\0")+b
        with tempfile.TemporaryDirectory() as t:
            out=Path(t);(out/"character-hq.glb").write_bytes(raw);main(out)
            d2,raw2=load(out/"character-web.glb")
            self.assertEqual(d2["accessors"],accessors)
            chunks=extract_views(d2,raw2)
            for i in range(5):
                v=views[i];self.assertEqual(chunks[i],bytes(b[v["byteOffset"]:v["byteOffset"]+v["byteLength"]]))
            self.assertEqual(Image.open(io.BytesIO(chunks[im])).getpixel((0,0))[3],128)
            self.assertEqual(json.loads((out/"web-report.json").read_text(encoding="utf-8"))["sparse_accessors"],1)
if __name__=="__main__":unittest.main()
