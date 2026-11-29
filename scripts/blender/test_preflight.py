from dataclasses import replace
import unittest
from character_geometry import proportions,head_surface,hair_surface,head_front_y
from preflight import check_closed_mesh,check_proportions

class CandidateTests(unittest.TestCase):
    def test_all_variants_and_poses(self):
        for i in range(12):
            for seated in (True,False):
                p=proportions(seated,i)
                check_proportions(p)
                self.assertLessEqual(check_closed_mesh(*head_surface(p.head_center,i))+check_closed_mesh(*hair_surface(p.head_center,i)),3500)
    def test_missing_face_fails(self):
        v,f=head_surface(1.6)
        with self.assertRaises(ValueError): check_closed_mesh(v,f[:-1])
    def test_reversed_face_fails(self):
        v,f=hair_surface(1.6)
        f[0]=tuple(reversed(f[0]))
        with self.assertRaises(ValueError): check_closed_mesh(v,f)
    def test_neck_gap_fails(self):
        p=proportions(False)
        with self.assertRaises(ValueError): check_proportions(replace(p,neck_bottom=p.collar_top+.02))
    def test_waist_gap_fails(self):
        p=proportions(True)
        with self.assertRaises(ValueError): check_proportions(replace(p,trouser_waist=p.jacket_hem-.02))
    def test_wholly_inverted_surface_fails(self):
        v,f=head_surface(1.6)
        with self.assertRaisesRegex(ValueError,"signed volume"): check_closed_mesh(v,[tuple(reversed(p)) for p in f])
    def test_unused_vertex_fails(self):
        v,f=head_surface(1.6)
        with self.assertRaisesRegex(ValueError,"unused"): check_closed_mesh(v+[(9,9,9)],f)
    def test_disconnected_mesh_fails(self):
        v,f=head_surface(1.6)
        v2=[(x+2,y,z) for x,y,z in v]
        with self.assertRaisesRegex(ValueError,"disconnected"): check_closed_mesh(v+v2,f+[tuple(i+len(v) for i in p) for p in f])
    def test_feature_anchors(self):
        for variant in range(12):
            for x,z in [(-.055,.026),(.055,.026),(-.025,-.075),(0,-.075),(.025,-.075)]:
                self.assertTrue(.08<head_front_y(x,z,variant)<.19)
if __name__=="__main__": unittest.main()

