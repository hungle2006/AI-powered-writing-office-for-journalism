import unittest,tempfile
from pathlib import Path
from prepare_asset import parse_glb,write_glb,choose,inspect,recolor
class TestPipeline(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.glb";write_glb(p,{"asset":{"version":"2.0"}},b"");self.assertEqual(parse_glb(p)[0]["asset"]["version"],"2.0")
    def test_clip_names_do_not_invent_read(self):
        d={"animations":[{"name":"Idle"},{"name":"Walking"},{"name":"Wave"}]}
        m=choose(d);self.assertEqual(set(m),{"idle_standing","walk_short","greeting"})
    def test_missing_skin_fails(self):
        with self.assertRaises(ValueError):inspect({})
    def test_missing_walk_fails(self):
        with self.assertRaises(ValueError):choose({"animations":[{"name":"Idle"}]})
    def test_preserve_skin_and_atlas(self):
        d={"materials":[{"name":"Skin"},{"name":"Jacket","pbrMetallicRoughness":{"baseColorTexture":{"index":0}}},{"name":"Hair"}]}
        m=recolor(d,{"suit":[0,1,0,1],"hair":[0,0,0,1],"tie":[1,0,0,1]})
        self.assertEqual(m,[{"material":"Hair","role":"hair"}])
if __name__=="__main__":unittest.main()
