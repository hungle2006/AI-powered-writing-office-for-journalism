"""Validate a public GitHub snapshot; emit a replacement transaction for D1."""
import argparse
import hashlib
import json
import re
import unicodedata
import sys
from datetime import datetime, timezone
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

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
    return validate_source(packet["sources"][0], SEED)


def validate_source(s, url, *, exact_id=False):
    if type(s) is not dict or set(s) != set(KEYS) or not all(type(s[k]) is str for k in KEYS):
        raise ValueError("Unexpected public source fields")
    if s["url"] != url or not 1 <= len(s["title"]) <= 512 or not 1 <= len(s["body"].encode()) <= 12_000:
        raise ValueError("Wrong public seed or outside size bounds")
    if any(ord(c) < 32 and c not in "\t\n" for k in KEYS for c in s[k]):
        raise ValueError("Unexpected control character")
    if not all(re.fullmatch(r"[a-f0-9]{64}", s[k]) for k in ("id", "raw_sha256", "body_sha256")):
        raise ValueError("Invalid digest")
    digest = hashlib.sha256(s["body"].encode()).hexdigest()
    if digest != s["body_sha256"]:
        raise ValueError("Source digest mismatch")
    if exact_id and hashlib.sha256("\n".join(s[k] for k in ("url", "raw_sha256", "body_sha256", "title")).encode()).hexdigest() != s["id"]:
        raise ValueError("Snapshot ID mismatch")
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


CORPUS_MAX = 128_000


def load_corpus(raw):
    from services.search_engine.reviewed_sources import REVIEWED_CORPORA

    if len(raw) > CORPUS_MAX:
        raise ValueError("Corpus too large")
    packet = json.loads(raw, object_pairs_hook=reject_duplicate)
    if (type(packet) is not dict or set(packet) != {"schema", "sources"} or
            type(packet["schema"]) is not str or type(packet["sources"]) is not list):
        raise ValueError("Invalid reviewed corpus")
    urls = REVIEWED_CORPORA.get(packet["schema"])
    if not urls or len(packet["sources"]) != len(urls):
        raise ValueError("Incomplete reviewed corpus")
    return [validate_source(s, url, exact_id=True) for s, url in zip(packet["sources"], urls)]


def fold(text):
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.category(c).startswith("M"))


def corpus_commands(sources):
    # Stage immutable rows first. Only a complete set of exact IDs can become active.
    # Run the returned commands in order as one D1 binding batch where available.
    columns = ",".join(KEYS)
    # Identical IDs from the legacy snapshot keep their original retrieval timestamp.
    values = ",".join("?" for _ in KEYS[:-1])
    timestamp = "COALESCE((SELECT fetched_at FROM native_batch_page WHERE id=?),?)"
    commands = []
    for source in sources:
        commands.extend([
            {"sql": f"INSERT OR IGNORE INTO native_corpus_snapshot({columns}) VALUES({values},{timestamp})",
             "params": [source[k] for k in KEYS[:-1]] + [source["id"], source["fetched_at"]]},
            {"sql": "INSERT INTO native_corpus_fts(rowid,title,body) "
                    "SELECT seq,?,? FROM native_corpus_snapshot s WHERE s.id=? AND NOT EXISTS "
                    "(SELECT 1 FROM native_corpus_fts f WHERE f.rowid=s.seq)",
             "params": [fold(source["title"]), fold(source["body"]), source["id"]]},
        ])
    ids = json.dumps([s["id"] for s in sources], separators=(",", ":"))
    commands.append({
        "sql": "INSERT INTO native_corpus_active(slot,ids) SELECT 1,? "
               "WHERE (SELECT count(*) FROM native_corpus_snapshot s JOIN native_corpus_fts f "
               "ON f.rowid=s.seq WHERE s.id IN (SELECT value FROM json_each(?)))=? "
               "ON CONFLICT(slot) DO UPDATE SET ids=excluded.ids",
        "params": [ids, ids, len(sources)],
    })
    # BM25 uses all FTS rows for its collection statistics, even when the
    # Worker filters hits by active IDs. Retain only active derived FTS rows;
    # immutable snapshot bodies, hashes and read-by-ID receipts stay intact.
    # Guard the cleanup in case activation did not succeed or a newer choice
    # won. Importing a previous release rebuilds its missing FTS rows above.
    commands.append({
        "sql": "DELETE FROM native_corpus_fts "
               "WHERE EXISTS (SELECT 1 FROM native_corpus_active WHERE slot=1 AND ids=?) "
               "AND rowid NOT IN (SELECT seq FROM native_corpus_snapshot "
               "WHERE id IN (SELECT value FROM json_each(?)))",
        "params": [ids, ids],
    })
    return commands

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--corpus", action="store_true")
    info = parser.parse_args()
    with info.snapshot.open("rb") as fp:
        raw = fp.read(CORPUS_MAX + 1 if info.corpus else 28_001)
    commands = corpus_commands(load_corpus(raw)) if info.corpus else ingest_commands(load_source(raw))
    print(json.dumps(commands, ensure_ascii=False))


if __name__ == "__main__":
    main()
