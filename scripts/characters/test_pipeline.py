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
    def test_triangle_crosses_footprint_without_inside_vertex(self):
        from seat_geometry import footprint_intervals,intersects_slab
        tri=[((-2,-2,.4),(2,-2,.4),(0,3,.4))]
        intervals=footprint_intervals(tri,-.1,.1,-.1,.1)
        self.assertTrue(intersects_slab(intervals,.41,.02))
        self.assertFalse(intersects_slab(intervals,.38,.02))
    def test_triangle_disjoint(self):
        from seat_geometry import footprint_intervals
        self.assertEqual(footprint_intervals([((2,2,0),(3,2,0),(2,3,0))],-.1,.1,-.1,.1),[])
    def test_search_avoids_lower_obstruction(self):
        from seat_geometry import search_seat
        support=[((-.2,-.2,.3),(.2,-.2,.3),(0,.3,.3))]
        obstruction=[((-.2,-.2,.293),(.2,-.2,.293),(0,.3,.293))]
        samples=[(x,y,.3) for x in (-.05,-.025,.025,.05) for y in (-.035,0,.04)]
        fit=search_seat(support+obstruction,samples,.2,0.)
        self.assertLess(fit["top"],.293)
        self.assertEqual(fit["surface_intersections"],0)
    def test_search_rejects_unphysical_height(self):
        from seat_geometry import search_seat
        with self.assertRaises(ValueError):search_seat([((-.2,-.2,.1),(.2,-.2,.1),(0,.3,.1))],[(x,y,.1) for x in (-.05,-.025,.025,.05) for y in (-.035,0,.04)],.2,0.)
if __name__=="__main__":unittest.main()
