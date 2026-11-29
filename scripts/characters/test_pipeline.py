import unittest,tempfile
from pathlib import Path
from prepare_asset import parse_glb,write_glb,choose,inspect,recolor
from motion_checks import sample_indices,sample_collection,displacement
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
    def test_rna_index_only_collection(self):
        class Collection:
            def __len__(self): return 1025
            def __getitem__(self,i):
                if not isinstance(i,int): raise TypeError("No slicing")
                return (i,0,0)
        points=sample_collection(Collection(),lambda p:p)
        self.assertEqual(len(points),256)
        self.assertEqual(points[0],(0,0,0));self.assertEqual(points[-1],(1024,0,0))
        self.assertEqual(len(set(points)),256)
    def test_small_samples(self):
        self.assertEqual(list(sample_indices(3)),[0,1,2])
        self.assertEqual(list(sample_indices(0)),[])
        self.assertEqual(list(sample_indices(100,1)),[0])
    def test_motion_validation(self):
        self.assertEqual(displacement([(0,0,0)],[(0,3,4)]),5)
        with self.assertRaises(ValueError):displacement([(0,0,0)],[])
        with self.assertRaises(ValueError):displacement([(0,0,0)],[(float("nan"),0,0)])
    def test_reject_unrelated_third_clip(self):
        with self.assertRaises(ValueError):choose({"animations":[{"name":"Idle"},{"name":"Walk"},{"name":"Punch"}]})
if __name__=="__main__":unittest.main()
