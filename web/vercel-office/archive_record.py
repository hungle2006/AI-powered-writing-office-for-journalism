"""Validate one explicitly chosen Common Crawl response record, without network I/O.

This is a narrow decoder, not an archive access policy or an HTML renderer.
Access checks and exact approval belong in the caller before reading a range.
"""
import base64
import hashlib
import re
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone

MAX_COMPRESSED_BYTES = 512_000
MAX_DECOMPRESSED_BYTES = 640_000
MAX_HEADER_BYTES = 16_384
MAX_BODY_BYTES = 512_000
CRLF = b"\r\n"
HEADER_SEPARATOR = CRLF * 2
HTML_TYPES = frozenset(("text/html", "application/xhtml+xml", "text/plain"))


class ArchiveRecordError(ValueError):
    """The record cannot be represented by this bounded read contract."""


@dataclass(frozen=True)
class ArchiveRecord:
    target: str
    timestamp: str
    record_id: str
    media_type: str
    charset: str | None
    body_sha256: str
    body: bytes


def _headers(section):
    first, *lines = section.split(CRLF)
    headers = {}
    for line in lines:
        name, colon, value = line.partition(b":")
        if (not colon or not re.fullmatch(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
                or re.search(rb"[\x00-\x1f\x7f]", value.strip(b" \t"))):
            raise ArchiveRecordError("Invalid archive header")
        headers.setdefault(name.decode("ascii").lower(), []).append(value.strip().decode("latin-1"))
    return first, headers


def _one(headers, name, default=None):
    values = headers.get(name, ())
    if len(values) > 1:
        raise ArchiveRecordError("Ambiguous archive header")
    return values[0] if values else default


def _split_record(raw):
    position = raw.find(HEADER_SEPARATOR, 0, MAX_HEADER_BYTES)
    if position < 0:
        raise ArchiveRecordError("Archive header missing or oversized")
    first, headers = _headers(raw[:position])
    return first, headers, raw[position + len(HEADER_SEPARATOR):]


def _stamp(value):
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value or ""):
            return None
        return datetime.fromisoformat(value[:-1]).replace(tzinfo=timezone.utc).strftime("%Y%m%d%H%M%S")
    except ValueError:
        return None


def decode_response(compressed, *, target, timestamp, cdx_digest):
    """Accept one complete response with exact target, date, and payload digest."""
    if not isinstance(compressed, bytes) or not 0 < len(compressed) <= MAX_COMPRESSED_BYTES:
        raise ArchiveRecordError("Compressed range outside byte budget")
    member = zlib.decompressobj(wbits=31)
    try:
        raw = member.decompress(compressed, MAX_DECOMPRESSED_BYTES + 1)
    except zlib.error:
        raise ArchiveRecordError("Invalid archive compression") from None
    if (len(raw) > MAX_DECOMPRESSED_BYTES or not member.eof
            or member.unused_data or member.unconsumed_tail):
        raise ArchiveRecordError("Expected one complete bounded gzip member")
    first, warc, payload = _split_record(raw)
    length = _one(warc, "content-length", "")
    record_id = _one(warc, "warc-record-id", "")
    if (first not in (b"WARC/1.0", b"WARC/1.1")
            or _one(warc, "warc-type") != "response" or "warc-truncated" in warc
            or _one(warc, "content-type", "").lower() != "application/http; msgtype=response"
            or not isinstance(target,str) or not target
            or _one(warc, "warc-target-uri") != target
            or not isinstance(timestamp,str) or not re.fullmatch(r"[0-9]{14}",timestamp)
            or _stamp(_one(warc, "warc-date")) != timestamp
            or not re.fullmatch(r"<urn:uuid:[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}>", record_id)
            or not re.fullmatch(r"[0-9]{1,7}", length)
            or len(payload) != int(length) + len(HEADER_SEPARATOR)
            or not payload.endswith(HEADER_SEPARATOR)):
        raise ArchiveRecordError("Archive record does not match the approved capture")
    status, headers, body = _split_record(payload[:-len(HEADER_SEPARATOR)])
    if (not re.fullmatch(rb"HTTP/1\.[01] 200(?: [ -~]*)?", status)
            or "transfer-encoding" in headers or "www-authenticate" in headers
            or "location" in headers or "content-range" in headers
            or _one(headers, "content-encoding", "identity").lower() != "identity"
            or not 0 < len(body) <= MAX_BODY_BYTES):
        raise ArchiveRecordError("Unsupported archived HTTP response")
    original_length = _one(headers, "content-length")
    if original_length is not None and (not re.fullmatch(r"[0-9]{1,7}", original_length) or int(original_length) != len(body)):
        raise ArchiveRecordError("Archived HTTP body length mismatch")
    robots = " ".join(headers.get("x-robots-tag", ())).lower()
    if set(re.findall(r"[a-z]+", robots)) & {"noindex", "noarchive", "none", "nosnippet"}:
        raise ArchiveRecordError("Archived response disallows reuse")
    mime, _, parameters = _one(headers, "content-type", "").lower().partition(";")
    if mime.strip() not in HTML_TYPES:
        raise ArchiveRecordError("Unsupported archive media")
    charset = None
    if parameters:
        match = re.fullmatch(r'\s*charset\s*=\s*"?([a-z0-9-]{1,32})"?\s*', parameters)
        if not match:
            raise ArchiveRecordError("Unsupported archive media parameters")
        charset = match[1]
    digest = base64.b32encode(hashlib.sha1(body).digest()).decode("ascii")
    if digest != cdx_digest or _one(warc, "warc-payload-digest") != "sha1:" + digest:
        raise ArchiveRecordError("Archive payload integrity mismatch")
    return ArchiveRecord(target, timestamp, record_id, mime.strip(), charset,
                         hashlib.sha256(body).hexdigest(), body)
