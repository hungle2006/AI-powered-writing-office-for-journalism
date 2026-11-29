from dataclasses import replace
import unittest
from character_geometry import proportions,head_surface,hair_surface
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
if __name__=="__main__": unittest.main()
