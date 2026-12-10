"""Export one reviewed public seed for the read-only GitHub/D1 pilot."""
import argparse
import json
import tempfile
from contextlib import closing
from pathlib import Path

from .engine import Engine, sha

SEED = "https://example.org/"
FIELDS = ("id", "url", "title", "body", "body_sha256", "raw_sha256", "fetched_at")
MAX_BODY_BYTES = 12_000


def export_snapshot(engine):
    rows = engine.db.execute(
        """SELECT s.* FROM current_pages p JOIN snapshots s ON s.id=p.snapshot_id
           WHERE p.url=? AND s.url=p.url""",
        (SEED,),
    ).fetchall()
    if len(rows) != 1:
        raise ValueError("The reviewed seed did not produce one indexed page")
    row = dict(rows[0])
    if tuple(row) != FIELDS or not row["body"] or len(row["body"].encode()) > MAX_BODY_BYTES:
        raise ValueError("The indexed source exceeds the batch contract")
    if sha(row["body"].encode()) != row["body_sha256"]:
        raise ValueError("The indexed source digest does not match")
    return {"schema": "office.native-search-batch.v1", "sources": [row]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="office-search-batch-") as tmp:
        path = Path(tmp) / "search.sqlite"
        with closing(Engine(path)) as engine:
            engine.enqueue(SEED)
            result = engine.crawl(1, 0)
            if result["indexed"] != 1:
                raise SystemExit("Public seed unavailable; previous index must not be replaced: " +
                                 json.dumps(result.get("error_reasons", {})))
        with closing(Engine(path, readonly=True)) as engine:
            content = export_snapshot(engine)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(content, ensure_ascii=False, sort_keys=True) + "\n")
    print("Exported one real public snapshot (no AI calls)")


if __name__ == "__main__":
    main()
