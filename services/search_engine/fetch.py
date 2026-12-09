"""Bounded HTTPS transport. No redirects, proxies, cookies or private addresses."""
import http.client
import ipaddress
import re
import socket
import ssl
from urllib.parse import urlsplit, urlunsplit

UA = "OfficeResearchBot"
MAX_BYTES = 1_000_000

class FetchError(ValueError):
    pass

def canonical(url):
    if not isinstance(url, str) or not 1 <= len(url) <= 2048 or re.search(r"[\x00-\x20\\\x7f]", url):
        raise FetchError("Invalid URL")
    try:
        p = urlsplit(url)
        if p.scheme != "https" or p.username is not None or p.password is not None or p.port not in (None, 443):
            raise FetchError("Only public HTTPS on port 443")
        host = (p.hostname or "").encode("idna").decode("ascii").lower().rstrip(".")
        if len(host)>253 or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?", host):
            raise FetchError("Public DNS hostname required")
        if host.endswith((".local", ".internal", ".localhost", ".onion", ".test", ".invalid")):
            raise FetchError("Private hostname")
        path = p.path or "/"
        if not path.isascii() or not p.query.isascii() or re.search(r"%(?:0[0-9a-f]|1[0-9a-f]|7f|5c)", path+"?"+p.query, re.I):
            raise FetchError("Invalid encoded path")
        return urlunsplit(("https", host, path, p.query, ""))
    except (UnicodeError, ValueError) as exc:
        raise FetchError("Invalid public HTTPS URL") from exc

def resolve_public(host):
    try:
        addresses = list(dict.fromkeys(row[4][0] for row in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)))
    except OSError as exc:
        raise FetchError("DNS failure") from exc
    if not addresses or len(addresses)>32:
        raise FetchError("Invalid DNS response")
    for value in addresses:
        ip = ipaddress.ip_address(value)
        if not ip.is_global or ip.is_multicast or ip.is_reserved or getattr(ip, "ipv4_mapped", None) or getattr(ip,"scope_id",None):
            raise FetchError("Non-public DNS address")
    return addresses

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, address):
        super().__init__(host,443,timeout=8,context=ssl.create_default_context())
        self.address = address
    def connect(self):
        # Numeric address chosen after validation: no second DNS resolution of hostname.
        sock = socket.create_connection((self.address,443),timeout=self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock,server_hostname=self.host)
        except BaseException:
            sock.close()
            raise

def fetch(url):
    url = canonical(url)
    p = urlsplit(url)
    address = resolve_public(p.hostname)[0]
    conn = PinnedHTTPS(p.hostname,address)
    try:
        conn.request("GET",p.path+("?" + p.query if p.query else ""),headers={
            "User-Agent":UA+"/0.1", "Accept":"text/html,text/plain,application/xml,text/xml,application/rss+xml,application/atom+xml",
            "Accept-Encoding":"identity", "Connection":"close"})
        r = conn.getresponse()
        status = r.status
        content_type = r.headers.get_content_type()
        if status != 200:
            return status,content_type,b""
        if r.getheader("Content-Encoding","identity").lower() != "identity":
            raise FetchError("Unsupported encoding")
        if content_type not in ("text/html","text/plain","application/xhtml+xml","application/xml","text/xml","application/rss+xml","application/atom+xml"):
            raise FetchError("Unsupported media")
        # Cap bytes; no auto-decompression.
        raw = r.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:
            raise FetchError("Body too large")
        return status,content_type,raw,r.getheader("X-Robots-Tag","")
    except (OSError,http.client.HTTPException) as exc:
        raise FetchError("HTTPS request failed") from exc
    finally:
        conn.close()
