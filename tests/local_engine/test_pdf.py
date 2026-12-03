import tempfile,unittest
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
from services.local_engine.files import FolderGrant,Denied
from services.local_engine.documents import extract
class PDF(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def write(self,name,text=True,encrypted=False):
  writer=PdfWriter();page=writer.add_blank_page(width=200,height=200)
  if text:
   font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
   page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
   stream=DecodedStreamObject();stream.set_data(b"BT /F1 12 Tf 20 100 Td (Evidence 42) Tj ET")
   page[NameObject("/Contents")]=writer._add_object(stream)
  if encrypted:writer.encrypt("test-password")
  with (self.root/name).open("wb") as out:writer.write(out)
 def test_text(self):
  self.write("a.pdf")
  with FolderGrant(self.root) as g:
   p=extract(g,"a.pdf")
   self.assertIn("Evidence 42",p["facts"][0]["text"])
   self.assertTrue(p["facts"][0]["location"]["document"].startswith("page:1:"))
   self.assertFalse(p["network_used"])
 def test_blank(self):
  self.write("blank.pdf",False)
  with FolderGrant(self.root) as g,self.assertRaises(Denied):extract(g,"blank.pdf")
 def test_encrypted(self):
  self.write("locked.pdf",encrypted=True)
  with FolderGrant(self.root) as g,self.assertRaises(Denied):extract(g,"locked.pdf")
 def test_invalid(self):
  (self.root/"bad.pdf").write_bytes(b"not pdf")
  with FolderGrant(self.root) as g,self.assertRaises(Denied):extract(g,"bad.pdf")
