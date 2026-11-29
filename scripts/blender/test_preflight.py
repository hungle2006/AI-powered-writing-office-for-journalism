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
                self.assertLessEqual(check_closed_mesh(*head_surface(p.head_center,i))+check_closed_mesh(*hair_surface(p.head_center,i)),4000)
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
            for x,z in [(-.043,.026),(.043,.026),(-.025,-.058),(0,-.058),(.025,-.058)]:
                self.assertTrue(.055<head_front_y(x,z,variant)<.18)
    def test_nose_projection(self):
        for i in range(12):
            self.assertGreater(head_front_y(0,-.016,i)-head_front_y(.043,-.016,i),.025)
    def test_visible_neck_proportion(self):
        for i in range(12):
            for seated in (True,False):
                p=proportions(seated,i)
                self.assertGreaterEqual(p.head_center-p.head_height-p.collar_top,.025)
                self.assertLessEqual(p.head_center-p.head_height-p.collar_top,.075)
if __name__=="__main__": unittest.main()


