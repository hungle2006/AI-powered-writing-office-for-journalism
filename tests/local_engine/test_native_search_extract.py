import unicodedata
import tempfile
import unittest

from services.search_engine.engine import Engine
from services.search_engine.extract import clean, extract


URL="https://example.org/catalog/"


class SearchExtractTests(unittest.TestCase):
    def test_clean_control_and_unicode_reference(self):
        for text in ["", "".join(map(chr,range(256))), "Việt\tNam\n😀", "\u2000\u2028\u2029\ud800"]:
            expected=" ".join("".join(c for c in text if ord(c)>=32 or c in "\n\t").split())
            self.assertEqual(clean(text),expected)

    def test_crawler_uses_http_charset_and_retains_original_excerpt(self):
        with tempfile.TemporaryDirectory() as path:
            engine=Engine(path+"/index.sqlite")
            try:
                engine.enqueue(URL)
                def transport(url):
                    if url.endswith("/robots.txt"):
                        return 404,"text/plain",b""
                    return 200,"text/html",'<title>Québec</title><p>Café à Québec.</p>'.encode("cp1252"),"","windows-1252"
                self.assertEqual(engine.crawl(1,0,transport=transport,sleep=lambda _:None)["indexed"],1)
                self.assertIn("Café à Québec.",engine.search("quebec")[0]["excerpt"])
            finally:
                engine.close()

    def test_utf8_default_html_and_plain(self):
        html="<title>Văn phòng</title><p>Tiếng Việt • 日本語</p><a href='muc'>Mục lục</a>"
        self.assertEqual(
            extract(URL,"text/html",html.encode()),
            ("Văn phòng","Tiếng Việt • 日本語\nMục lục",[URL+"muc"],False),
        )
        self.assertEqual(
            extract(URL,"text/plain","Café — Nhật Bản　日本".encode()),
            (URL,"Café — Nhật Bản 日本",[],False),
        )

    def test_explicit_http_latin1_and_cp1252(self):
        self.assertEqual(
            extract(URL,"text/plain","Café à Québec".encode("latin-1")," ISO-8859-1 ")[1],
            "Café à Québec",
        )
        raw='<meta charset="windows-1258"><title>Café €</title><p>“Bonjour”</p>'.encode("cp1252")
        self.assertEqual(
            extract(URL,"text/html",raw,"Windows-1252")[:2],
            ("Café €","“Bonjour”"),
        )

    def test_html_declared_windows_1258(self):
        raw='<head><meta charset="windows-1258"><title>Tiê\u0301ng Viê\u0323t</title></head><body><p>Ho\u0300a bi\u0300nh</p></body>'
        title,body,_,_=extract(URL,"text/html",raw.encode("cp1258"))
        self.assertEqual(unicodedata.normalize("NFC",title),"Tiếng Việt")
        self.assertEqual(unicodedata.normalize("NFC",body),"Hòa bình")

    def test_legacy_html_content_type_and_bounded_prescan(self):
        meta='<meta http-equiv="Content-Type" content="text/html; charset=windows-1252">'
        self.assertEqual(extract(URL,"text/html",(meta+"<p>Café €</p>").encode("cp1252"))[1],"Café €")
        prefix=" "*1024
        self.assertEqual(extract(URL,"text/html",(prefix+meta+"<p>日本</p>").encode())[1],"日本")
        self.assertEqual(extract(URL,"text/html",("<body>"+meta+"<p>日本</p></body>").encode())[1],"日本")
        self.assertEqual(extract(URL,"text/html",("<!--"+meta+"--><p>日本</p>").encode())[1],"日本")

    def test_bom_and_unknown_label(self):
        html='<meta charset=windows-1252><p>Tiếng Việt</p>'
        self.assertEqual(extract(URL,"text/html",html.encode("utf-8-sig"),"windows-1258")[1],"Tiếng Việt")
        self.assertEqual(extract(URL,"text/plain","日本".encode(),"not-a-charset")[1],"日本")

    def test_sitemap_and_rss_preserve_multilingual_links(self):
        sitemap='<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.org/tiếng-việt</loc></url></urlset>'
        self.assertEqual(
            extract(URL,"application/xml",sitemap.encode()),
            ("","",["https://example.org/tiếng-việt"],True),
        )
        rss='<?xml version="1.0" encoding="windows-1252"?><rss version="2.0"><channel><title>Café</title><item><link>café</link></item></channel></rss>'
        for media,charset in [("application/rss+xml",None),("text/xml","cp1252")]:
            self.assertEqual(extract(URL,media,rss.encode("cp1252"),charset),("","",[URL+"café"],True))

    def test_atom_href_and_xml_dtd_policy(self):
        atom='<feed xmlns="http://www.w3.org/2005/Atom"><entry><link href="日本"/></entry></feed>'
        self.assertEqual(extract(URL,"application/atom+xml",atom.encode())[2],[URL+"日本"])
        with self.assertRaisesRegex(ValueError,"DTD"):
            extract(URL,"application/xml",b"<!DOCTYPE rss><rss/>")
