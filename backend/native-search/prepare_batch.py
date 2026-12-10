"""Validate a public GitHub snapshot; emit a replacement transaction for D1."""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

SEED = "https://example.org/"
KEYS = ("id", "url", "title", "body", "body_sha256", "raw_sha256", "fetched_at")


def reject_duplicate(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("Duplicate JSON field")
        result[k] = v
    return result


def load_source(raw):
    if len(raw) > 28_000:
        raise ValueError("Snapshot too large")
    packet = json.loads(raw, object_pairs_hook=reject_duplicate)
    if (type(packet) is not dict or set(packet) != {"schema", "sources"} or
            packet["schema"] != "office.native-search-batch.v1" or
            type(packet["sources"]) is not list or len(packet["sources"]) != 1):
        raise ValueError("Unexpected snapshot envelope")
    s = packet["sources"][0]
    if type(s) is not dict or set(s) != set(KEYS) or not all(type(s[k]) is str for k in KEYS):
        raise ValueError("Unexpected public source fields")
    if s["url"] != SEED or not 1 <= len(s["title"]) <= 512 or not 1 <= len(s["body"].encode()) <= 12_000:
        raise ValueError("Wrong public seed or outside size bounds")
    if any(ord(c) < 32 and c not in "\t\n" for k in KEYS for c in s[k]):
        raise ValueError("Unexpected control character")
    if not all(re.fullmatch(r"[a-f0-9]{64}", s[k]) for k in ("id", "raw_sha256", "body_sha256")):
        raise ValueError("Invalid digest")
    digest = hashlib.sha256(s["body"].encode()).hexdigest()
    if digest != s["body_sha256"]:
        raise ValueError("Source digest mismatch")
    ts = datetime.fromisoformat(s["fetched_at"])
    if ts.utcoffset() is None or len(s["fetched_at"]) > 48 or ts.astimezone(timezone.utc).utcoffset() != ts.utcoffset():
        raise ValueError("Expected a bounded UTC timestamp")
    return s


def ingest_commands(source):
    # Fixed table names and placeholders: retrieved content is only data.
    columns = ",".join(KEYS)
    values = ",".join("?" for _ in KEYS)
    return [
        {"sql": "DELETE FROM native_batch_fts"},
        {"sql": "DELETE FROM native_batch_page"},
        {"sql": f"INSERT INTO native_batch_page(slot,{columns}) VALUES(1,{values})",
         "params": [source[k] for k in KEYS]},
        {"sql": "INSERT INTO native_batch_fts(rowid,title,body) VALUES(1,?,?)",
         "params": [source["title"], source["body"]]},
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    info = parser.parse_args()
    with info.snapshot.open("rb") as fp:
        source = load_source(fp.read(28_001))
    print(json.dumps(ingest_commands(source), ensure_ascii=False))


if __name__ == "__main__":
    main()
