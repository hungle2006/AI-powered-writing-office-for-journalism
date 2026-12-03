import tempfile, unittest, zipfile
from pathlib import Path
from services.local_engine.files import FolderGrant,Denied
from services.local_engine.documents import extract
class Documents(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def pack(self,name,entries):
  with zipfile.ZipFile(self.root/name,"w") as z:
   for k,v in entries.items():z.writestr(k,v)
 def test_docx(self):
  self.pack("a.docx",{"word/document.xml":'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>Evidence</w:t></w:r></w:p></w:document>'})
  with FolderGrant(self.root) as g:self.assertEqual(extract(g,"a.docx")["facts"][0]["text"],"Evidence")
 def test_xlsx_formula_skipped(self):
  self.pack("a.xlsx",{"xl/worksheets/sheet1.xml":'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><c r="A1"><v>42</v></c><c r="A2"><f>1+1</f><v>2</v></c></worksheet>'})
  with FolderGrant(self.root) as g:self.assertEqual([x["text"] for x in extract(g,"a.xlsx")["facts"]],["42"])
 def test_traversal(self):
  self.pack("a.docx",{"../bad":"x"})
  with FolderGrant(self.root) as g,self.assertRaises(Denied):extract(g,"a.docx")
 def test_dtd(self):
  self.pack("a.docx",{"word/document.xml":'<!DOCTYPE a [<!ENTITY x "bad">]><a>&x;</a>'})
  with FolderGrant(self.root) as g,self.assertRaises(Denied):extract(g,"a.docx")
 def test_external(self):
  self.pack("a.xlsx",{"xl/externalLinks/externalLink1.xml":"bad"})
  with FolderGrant(self.root) as g,self.assertRaises(Denied):extract(g,"a.xlsx")
 def test_symlink(self):
  self.pack("a.docx",{"word/document.xml":"<a/>"});(self.root/"b.docx").symlink_to(self.root/"a.docx")
  with FolderGrant(self.root) as g,self.assertRaises(OSError):extract(g,"b.docx")
