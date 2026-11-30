import unittest
from editorial import execute
class TestEditorial(unittest.TestCase):
    def test_all_roles(self):
        x=execute({"topic":"Kiểm tra dữ liệu","kind":"academic","sources":[{"title":"Nguồn A","text":"Đây là tài liệu khảo sát được cung cấp. Tổng số quan sát được báo cáo là 42.","url":"https://example.org"}]})
        self.assertEqual(len(x["notes"]),12);self.assertEqual(x["status"],"awaiting_approval");self.assertTrue(all(v["pass"] for v in x["checks"]));self.assertIn("[S1]",x["draft"]);self.assertFalse(x["external_verification"])
    def test_reject_empty(self):
        with self.assertRaises(ValueError):execute({"topic":"test","sources":[]})
    def test_reject_bad_url(self):
        with self.assertRaises(ValueError):execute({"topic":"test","sources":[{"title":"a","text":"sufficient content for testing","url":"javascript:alert(1)"}]})
if __name__=="__main__":unittest.main()
