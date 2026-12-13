"""Export reviewed public sources for the read-only GitHub/D1 corpus."""
import argparse
import json
import tempfile
from contextlib import closing
from pathlib import Path

from .engine import Engine, sha
from .fetch import fetch
from .reviewed_sources import SAMPLE, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, collect_indicators, collect_vgp

SEED = SAMPLE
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
    parser.add_argument("--corpus", action="store_true", help="include reviewed World Bank data")
    parser.add_argument("--include-vgp", action="store_true", help="add the dated VGP observation")
    parser.add_argument("--expanded", action="store_true", help="candidate v4; four additional reviewed WDI indicators")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.expanded and not (args.corpus and args.include_vgp):
        parser.error("--expanded requires --corpus --include-vgp")
    if args.include_vgp and not args.corpus:
        parser.error("--include-vgp requires --corpus")
    with tempfile.TemporaryDirectory(prefix="office-search-batch-") as tmp:
        path = Path(tmp) / "search.sqlite"
        with closing(Engine(path)) as engine:
            engine.enqueue(SEED)
            result = engine.crawl(1, 0)
            if result["indexed"] != 1:
                raise SystemExit("Public seed unavailable; previous index must not be replaced: " +
                                 json.dumps(result.get("error_reasons", {})))
            content = export_snapshot(engine)
            if args.corpus:
                content["schema"] = SCHEMA_V4 if args.expanded else SCHEMA_V3 if args.include_vgp else SCHEMA_V2
                content["sources"].extend(collect_indicators(engine, fetch))
                if args.include_vgp:
                    content["sources"].append(collect_vgp(engine, fetch))
                if args.expanded:
                    content["sources"].extend(collect_indicators(engine, fetch, expanded=True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(content, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"Exported {len(content['sources'])} public snapshots (no AI calls)")


if __name__ == "__main__":
    main()
