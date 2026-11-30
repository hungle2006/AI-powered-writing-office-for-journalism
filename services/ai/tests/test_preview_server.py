import tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from preview_server import Workflow
class TestPreview(unittest.TestCase):
    def test_real_fixture_approval(self):
        with tempfile.TemporaryDirectory() as d:
            w=Workflow(d);r=w.run();self.assertEqual(r["status"],"awaiting_approval");self.assertEqual(r["facts"],{"count":3,"mean":"4"})
            with self.assertRaises(ValueError):w.run()
            self.assertEqual(w.approve(True)["status"],"approved")
            self.assertEqual(w.run()["status"],"awaiting_approval");self.assertEqual(w.approve(False)["status"],"rejected")
if __name__=="__main__":unittest.main()
