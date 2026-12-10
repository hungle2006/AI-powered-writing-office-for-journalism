"""Validate bounded native evidence receipts; never certify scientific claims.

The frozen packet hash is an integrity check, not authentication or proof that an
excerpt is true. A trusted snapshot reader can verify exact text at its offset.
"""
import hashlib
from datetime import datetime
import hmac
import json
import re
from urllib.parse import urlsplit

from .fetch import canonical


MAX_PACKETS = 5
MAX_SOURCES_PER_PACKET = 5
MAX_EXCERPT = 700
MAX_SNAPSHOT_TEXT = 100_000
HEX = re.compile(r"[a-f0-9]{64}")
CITATION = re.compile(r"\[(web-[^\[\]\n]*)\]")
UTC_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?\+00:00")
SOURCE_KEYS = frozenset((
    "id", "evidence_id", "url", "title", "excerpt", "offset", "body_sha256",
    "raw_sha256", "fetched_at", "verification",
))
LIMITATIONS = (
    "Retrieved excerpts and their provenance are not independently fact verified.",
    "Host counts are not evidence of independent corroboration.",
    "Different snapshots of the same URL may disagree; inspect them manually.",
)


def _text(value, limit):
    return (isinstance(value, str) and 1 <= len(value) <= limit and bool(value.strip())
            and not any((ord(c) < 32 and c not in "\n\t") or 0xD800 <= ord(c) <= 0xDFFF
                        for c in value))


def _hash(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _source(row):
    if (not isinstance(row, dict) or set(row) != SOURCE_KEYS
            or any(not isinstance(row[k], str) or not HEX.fullmatch(row[k])
                   for k in ("id", "body_sha256", "raw_sha256"))
            or not _text(row["title"], 2048) or not _text(row["excerpt"], MAX_EXCERPT)
            or not isinstance(row["fetched_at"], str) or not UTC_TIMESTAMP.fullmatch(row["fetched_at"])
            or type(row["offset"]) is not int or not 0 <= row["offset"] < MAX_SNAPSHOT_TEXT
            or row["offset"] + len(row["excerpt"]) > MAX_SNAPSHOT_TEXT
            or row["verification"] != "retrieved_not_fact_verified"
            or canonical(row["url"]) != row["url"]):
        raise ValueError("Invalid native evidence source")
    try:
        datetime.fromisoformat(row["fetched_at"])
    except ValueError:
        raise ValueError("Invalid native snapshot timestamp") from None
    snapshot_id = _hash("\n".join(row[k] for k in ("url", "raw_sha256", "body_sha256", "title")))
    evidence_id = "web-" + snapshot_id[:24] + "-" + str(row["offset"])
    if row["id"] != snapshot_id or row["evidence_id"] != evidence_id:
        raise ValueError("Native snapshot or evidence identifier mismatch")
    return row


def _checked_packet(receipt):
    if not isinstance(receipt, dict) or set(receipt) != {"packet", "sha256"}:
        raise ValueError("Invalid native evidence receipt")
    packet, digest = receipt["packet"], receipt["sha256"]
    if (not isinstance(packet, dict) or set(packet) != {"schema", "query", "sources", "notice"}
            or packet["schema"] != "office.web-evidence.v1"
            or not _text(packet["query"], 300) or not _text(packet["notice"], 500)
            or not isinstance(packet["sources"], list) or len(packet["sources"]) > MAX_SOURCES_PER_PACKET
            or not isinstance(digest, str) or not HEX.fullmatch(digest)):
        raise ValueError("Invalid native evidence packet")
    for row in packet["sources"]:
        _source(row)
    canonical_packet = json.dumps(packet, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if not hmac.compare_digest(_hash(canonical_packet), digest):
        raise ValueError("Native evidence packet digest mismatch")
    return packet, digest


def verify_packets(packets, read_source=None):
    """Check frozen native receipts, or also re-read the exact excerpts in-process.

    read_source, if supplied, must be a trusted Engine.read-style function
    (snapshot_id, offset, length). The function never calls a network transport.
    Excerpt conflicts fail closed for the affected snapshot.
    """
    if not isinstance(packets, (list, tuple)) or len(packets) > MAX_PACKETS:
        raise ValueError("Native evidence packet budget exceeded")
    if read_source is not None and not callable(read_source):
        raise ValueError("Invalid snapshot reader")
    by_position, by_id, urls, conflicts, excluded, digests = {}, {}, {}, [], set(), []
    for receipt in packets:
        packet, digest = _checked_packet(receipt)
        if digest not in digests:
            digests.append(digest)
        for row in packet["sources"]:
            sid, offset, evidence_id = row["id"], row["offset"], row["evidence_id"]
            if read_source is not None:
                original = read_source(sid, offset, len(row["excerpt"]))
                if not isinstance(original, dict) or original != {k:v for k,v in row.items() if k != "evidence_id"}:
                    raise ValueError("Native evidence does not match the trusted snapshot")
            key = (sid, offset)
            other_sid = by_id.setdefault(evidence_id, sid)
            if other_sid != sid and not {sid, other_sid} <= excluded:
                excluded.update((sid, other_sid))
                conflicts.append({"type": "ambiguous_evidence_id", "evidence_id": evidence_id})
            for (old_id, old_offset), old in by_position.items():
                if old_id != sid or sid in excluded:
                    continue
                start = max(offset, old_offset)
                stop = min(offset + len(row["excerpt"]), old_offset + len(old["excerpt"]))
                if (row["fetched_at"] != old["fetched_at"] or
                        (offset == old_offset and row != old) or
                        (start < stop and row["excerpt"][start-offset:stop-offset] != old["excerpt"][start-old_offset:stop-old_offset])):
                    excluded.add(sid)
                    conflicts.append({"type": "snapshot_excerpt_conflict", "snapshot_id": sid})
                    break
            by_position.setdefault(key, dict(row))
            urls.setdefault(row["url"], set()).add(sid)
    for url, snapshots in urls.items():
        if len(snapshots) > 1:
            conflicts.append({"type": "multiple_snapshots", "url": url, "snapshot_ids": sorted(snapshots)})
    sources = [row for (sid, _), row in by_position.items() if sid not in excluded]
    hosts = {}
    snapshots = set()
    for row in sources:
        if row["id"] not in snapshots:
            host = urlsplit(row["url"]).hostname
            hosts[host] = hosts.get(host, 0) + 1
            snapshots.add(row["id"])
    return {"sources": sources,
            "status": "conflict_requires_review" if conflicts else "sources_ready" if sources else "no_sources",
            "verification": "trusted_snapshot_offsets_checked" if read_source is not None else "packet_integrity_only",
            "conflicts": conflicts, "host_counts": hosts, "packet_sha256": digests,
            "limitations": list(LIMITATIONS)}


def review_citations(text, sources):
    """Check ID membership only; citations do not establish factual support."""
    if (not isinstance(text, str) or not 1 <= len(text) <= 12_000
            or any(0xD800 <= ord(c) <= 0xDFFF for c in text)):
        raise ValueError("Draft exceeds citation-check budget")
    if not isinstance(sources, list) or len(sources) > MAX_PACKETS * MAX_SOURCES_PER_PACKET:
        raise ValueError("Citation source budget exceeded")
    known = {_source(row)["evidence_id"] for row in sources}
    cited = list(dict.fromkeys(CITATION.findall(text)))
    used = [eid for eid in cited if eid in known]
    unknown = [eid for eid in cited if eid not in known]
    return {"citation_id_check": "unknown" if unknown else "known_ids_only" if used else "missing",
            "cited_ids": used, "unknown_ids": [eid[:96] for eid in unknown[:24]], "unknown_count": len(unknown),
            "claim_review": "required",
            "limitation": "Citation ID membership does not verify excerpts, facts, or claims."}
