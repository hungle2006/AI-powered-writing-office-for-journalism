"""Extract bounded text and links. Markup is never executed."""
from html.parser import HTMLParser
from urllib.parse import urljoin
from xml.etree import ElementTree as ET
import re

SKIP={"script","style","noscript","template","svg","nav","footer","header","aside"}
BLOCK={"p","div","article","section","h1","h2","h3","h4","li","br","tr","blockquote"}

XML_MEDIA={"application/xml","text/xml","application/rss+xml","application/atom+xml"}
ENCODINGS={
    "utf-8":"utf-8", "utf8":"utf-8",
    "iso-8859-1":"latin-1", "iso8859-1":"latin-1", "latin-1":"latin-1", "latin1":"latin-1",
    "windows-1252":"cp1252", "cp1252":"cp1252",
    "windows-1258":"cp1258", "cp1258":"cp1258",
}
HTML_CHARSET=re.compile(r"""(?:^|;)\s*charset\s*=\s*(?:"([^"]+)"|'([^']+)'|([^;\s]+))""",re.I)
XML_DECLARATION=re.compile(br"""^<\?xml(?=\s)[^?]*?\bencoding\s*=\s*(?:"([^"]+)"|'([^']+)')[^?]*\?>""",re.I)

def allowed_encoding(label):
    if not isinstance(label,str) or len(label)>80 or not label.isascii():
        return None
    return ENCODINGS.get(label.strip().lower())

class HtmlEncoding(HTMLParser):
    """Recognize declared encodings from a bounded HTML prefix, never body text."""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.encoding=None
        self.done=False

    def handle_starttag(self,tag,attrs):
        if tag=="body":
            self.done=True
        if self.done or self.encoding or tag!="meta":
            return
        attrs=dict(attrs)
        self.encoding=allowed_encoding(attrs.get("charset"))
        if not self.encoding and (attrs.get("http-equiv") or "").strip().lower()=="content-type":
            match=HTML_CHARSET.search(attrs.get("content") or "")
            if match:
                self.encoding=allowed_encoding(next(x for x in match.groups() if x is not None))

    def handle_endtag(self,tag):
        if tag=="head":
            self.done=True

def decode(media,raw,charset):
    """UTF-8 BOM > supported HTTP charset > supported document declaration > UTF-8."""
    xml=media in XML_MEDIA
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig",errors="strict" if xml else "replace")
    encoding=allowed_encoding(charset)
    if encoding is None and xml:
        declaration=XML_DECLARATION.match(raw[:1024])
        if declaration:
            label=next(x for x in declaration.groups() if x is not None).decode("ascii",errors="replace")
            encoding=allowed_encoding(label)
            if encoding is None:
                raise ValueError("Unsupported XML encoding")
    elif encoding is None and media in {"text/html","application/xhtml+xml"}:
        prescan=HtmlEncoding()
        prescan.feed(raw[:1024].decode("latin-1"))
        prescan.close()
        encoding=prescan.encoding
    return raw.decode(encoding or "utf-8",errors="strict" if xml else "replace")

_CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f]')

def clean(s):
    return " ".join(_CONTROL.sub("", s).split())

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip=[]
        self.title=False
        self.titles=[]
        self.parts=[]
        self.links=[]
        self.noindex=False
        self.nofollow=False
        self.in_title=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="meta" and (a.get("name") or "").lower() in ("robots","officeresearchbot"):
            directives=set(re.split(r"[\s,]+",(a.get("content") or "").lower()))
            self.noindex |= bool(directives & {"noindex","none"})
            self.nofollow |= bool(directives & {"nofollow","none"})
        if tag=="a" and a.get("href") and len(self.links)<500 and "nofollow" not in (a.get("rel") or "").lower().split():
            self.links.append(a["href"])
        if tag in SKIP:
            self.skip.append(tag)
        if tag=="title":
            self.in_title=True
        if tag in BLOCK and not self.skip:
            self.parts.append("\n")
    def handle_endtag(self,tag):
        if tag in self.skip:
            del self.skip[len(self.skip)-1-self.skip[::-1].index(tag):]
        if tag=="title":
            self.in_title=False
        if tag in BLOCK and not self.skip:
            self.parts.append("\n")
    def handle_data(self,data):
        if self.in_title:
            self.titles.append(data)
        elif not self.skip:
            self.parts.append(data)

def extract(url,media,raw,charset=None):
    s=decode(media,raw,charset)
    if media in XML_MEDIA:
        if "\x00" in s:
            raise ValueError("NUL prohibited in XML")
        if re.search(r"<!\s*(?:DOCTYPE|ENTITY)",s,re.I):
            raise ValueError("DTD prohibited")
        if "<!DOCTYPE" in s.upper() or "<!ENTITY" in s.upper():
            raise ValueError("Disallowed XML DTD/ENTITY declaration")
        root=ET.fromstring(s)
        links=[]
        for el in root.iter():
            tag=el.tag.rsplit("}",1)[-1]
            if tag=="loc" or tag=="link":
                value=el.get("href") or el.text
                if value and len(links)<500:
                    links.append(urljoin(url,value.strip()))
        return "", "", links, True
    if media=="text/plain":
        return url,clean(s)[:100000],[],False
    p=Page()
    p.feed(s)
    p.close()
    content="\n".join(filter(None,(clean(line) for line in "".join(p.parts).splitlines())))[:100000]
    return clean(" ".join(p.titles))[:300] or url,content,[] if p.nofollow else [urljoin(url,x) for x in p.links],p.noindex
