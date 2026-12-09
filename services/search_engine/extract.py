"""Extract bounded text and links. Markup is never executed."""
from html.parser import HTMLParser
from urllib.parse import urljoin
from xml.etree import ElementTree as ET
import re

SKIP={"script","style","noscript","template","svg","nav","footer","header","aside"}
BLOCK={"p","div","article","section","h1","h2","h3","h4","li","br","tr","blockquote"}

def clean(s):
    return " ".join("".join(c for c in s if ord(c)>=32 or c in "\n\t").split())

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

def extract(url,media,raw):
    s=raw.decode("utf-8",errors="replace")
    if media in ("application/xml","text/xml","application/rss+xml","application/atom+xml"):
        if re.search(r"<!\s*(?:DOCTYPE|ENTITY)",s,re.I):
            raise ValueError("DTD prohibited")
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
