"""Bounded HTTPS transport. No redirects, proxies, cookies or private addresses."""
import base64
import http.client
import json
import ipaddress
import re
import socket
import ssl
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

UA = "OfficeResearchBot"
MAX_BYTES = 1_000_000
TOTAL_SECONDS = 20

class FetchError(ValueError):
    def __init__(self,message,code="fetch_error"):
        super().__init__(message)
        self.code=code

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
        raise FetchError("DNS failure","dns_failure") from exc
    if not addresses or len(addresses)>32:
        raise FetchError("Invalid DNS response","dns_response_denied")
    for value in addresses:
        ip = ipaddress.ip_address(value)
        if (not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_unspecified
                or ip.is_multicast or ip.is_reserved or getattr(ip, "is_site_local", False)
                or getattr(ip, "ipv4_mapped", None) or getattr(ip, "sixtofour", None)
                or getattr(ip, "teredo", None) or getattr(ip, "scope_id", None)):
            raise FetchError("Non-public DNS address","dns_address_denied")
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

def _fetch_https(url):
    url = canonical(url)
    p = urlsplit(url)
    reviewed_wdi = (p.hostname == "api.worldbank.org" and p.query == "date=2024&format=json" and
                    p.path in tuple("/v2/country/VNM/indicator/" + key for key in (
                        "SP.POP.TOTL", "SP.DYN.LE00.IN", "NY.GDP.PCAP.CD", "NY.GDP.MKTP.KD.ZG",
                        "EG.ELC.ACCS.ZS", "IT.NET.USER.ZS")))
    registry = False
    if p.hostname == "www.ebi.ac.uk" and p.path == "/europepmc/webservices/rest/search":
        try:
            items = parse_qsl(p.query, strict_parsing=True, max_num_fields=4)
            fields = dict(items)
            query = fields.get("query", "")
            registry = (len(items) == 4 and list(fields) == ["query", "format", "resultType", "pageSize"]
                        and fields["format"] == "json" and fields["resultType"] == "lite"
                        and fields["pageSize"] in tuple(str(n) for n in range(1, 11))
                        and 1 <= len(query) <= 180 and not any(ord(c)<32 or ord(c)==127 for c in query)
                        and urlencode(items) == p.query)
        except (ValueError, KeyError):
            pass
    json_allowed = reviewed_wdi or registry
    address = resolve_public(p.hostname)[0]
    conn = PinnedHTTPS(p.hostname,address)
    try:
        conn.request("GET",p.path+("?" + p.query if p.query else ""),headers={
            "User-Agent":UA+"/0.1", "Accept":("application/json" if json_allowed else "text/html,text/plain,application/xml,text/xml,application/rss+xml,application/atom+xml"),
            "Accept-Encoding":"identity", "Connection":"close"})
        r = conn.getresponse()
        status = r.status
        content_type = r.headers.get_content_type()
        if status != 200:
            return status,content_type,b"","",None
        if r.getheader("Content-Encoding","identity").lower() != "identity":
            raise FetchError("Unsupported encoding","unsupported_content_encoding")
        if not (json_allowed and content_type == "application/json") and content_type not in ("text/html","text/plain","application/xhtml+xml","application/xml","text/xml","application/rss+xml","application/atom+xml"):
            raise FetchError("Unsupported media","unsupported_media")
        # Cap bytes; no auto-decompression.
        limit = 16_000 if reviewed_wdi else 128_000 if registry else MAX_BYTES
        raw = r.read(limit+1)
        if len(raw)>limit:
            raise FetchError("Body too large","body_limit")
        return status,content_type,raw,r.getheader("X-Robots-Tag",""),r.headers.get_content_charset()
    except TimeoutError as exc:
        raise FetchError("HTTPS I/O timed out","io_timeout") from exc
    except ssl.SSLError as exc:
        raise FetchError("TLS connection failed","tls_error") from exc
    except (OSError,http.client.HTTPException) as exc:
        raise FetchError("HTTPS request failed","https_error") from exc
    finally:
        conn.close()


def fetch(url):
    """Bound resolver, TLS, headers and body together, not just socket idle time."""
    url = canonical(url)
    try:
        result = subprocess.run(
            [sys.executable, "-m", "services.search_engine.fetch"],
            input=url.encode("ascii"), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=TOTAL_SECONDS, check=True,
        )
    except subprocess.TimeoutExpired as exc:
        raise FetchError("Request deadline exceeded", "request_deadline") from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        raise FetchError("Fetch worker unavailable", "fetch_worker_error") from exc
    try:
        value = json.loads(result.stdout)
        if "error" in value:
            raise FetchError("Fetch rejected", value["error"])
        status, media, encoded, directive, charset = value["response"]
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > MAX_BYTES:
            raise ValueError("Worker exceeded byte limit")
        return status, media, raw, directive, charset
    except FetchError:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        raise FetchError("Invalid fetch worker response", "fetch_worker_error") from exc

def _worker():
    try:
        response = _fetch_https(sys.stdin.buffer.read(2049).decode("ascii"))
        status, media, raw, directive, charset = response
        result = {"response": [status, media, base64.b64encode(raw).decode("ascii"), directive, charset]}
    except FetchError as exc:
        result = {"error": exc.code}
    print(json.dumps(result, separators=(",", ":")))

if __name__ == "__main__":
    _worker()
