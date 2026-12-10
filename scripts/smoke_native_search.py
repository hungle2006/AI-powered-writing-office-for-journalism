"""One opt-in live smoke against an IANA example domain; no secrets or AI calls."""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.local_engine.queue import Queue
from services.search_engine.engine import Engine
from services.search_engine.research_orchestrator import advance, prepare, start
from services.search_engine.tools import prepare_research

SEED = "https://example.org/"

class SmokeOwner:
    def verified_owner(self):
        return "synthetic-ci-owner"

def research_smoke(path, engine):
    queue = Queue(path)
    gateway = SmokeOwner()
    try:
        preview = prepare(["example domain", "documentation examples"], min_origins=2)
        start(queue, gateway, "live-iana", preview, preview["approval_sha256"])
        result = None
        for _ in range(3):
            result = advance(queue, gateway, engine, "live-iana")
        report = result["tasks"][-1]["checkpoint"]
        return {"ok": result["status"] == "waiting_approval" and report.get("origin_count") == 1
                      and report.get("rounds_searched") == 2 and report.get("gap_requires_review") is True
                      and report.get("ai_calls") == 0,
                "rounds":report.get("rounds_searched"), "origins":report.get("origin_count"),
                "gap_requires_review":report.get("gap_requires_review")}
    finally:
        queue.close()

def main():
    with tempfile.TemporaryDirectory(prefix="office-search-smoke-") as work:
        path = Path(work) / "index.sqlite"
        start = time.monotonic()
        engine = Engine(path)
        try:
            engine.enqueue(SEED)
            crawl = engine.crawl(1, 0)
        finally:
            engine.close()
        crawl_ms = round((time.monotonic() - start) * 1000, 2)
        engine = Engine(path, readonly=True)
        try:
            start = time.monotonic()
            evidence = prepare_research(engine, "example domain")
            search_ms = round((time.monotonic() - start) * 1000, 2)
            sources = evidence["packet"]["sources"]
            ok = (crawl["indexed"] == 1 and len(sources) == 1 and
                  sources[0]["url"] == SEED and bool(sources[0]["excerpt"]) and
                  sources[0]["verification"] == "retrieved_not_fact_verified")
            research = research_smoke(Path(work)/"research.sqlite", engine) if ok else {"ok":False}
            print(json.dumps({
                "seed": SEED, "crawl": crawl, "crawl_ms": crawl_ms, "search_ms": search_ms,
                "sources_after_reopen": len(sources), "verified_retrieval": ok,
                "claims_independently_verified": False, "ai_calls": 0, "deep_research":research
            }, ensure_ascii=False))
            return 0 if ok and research["ok"] else 1
        finally:
            engine.close()

if __name__ == "__main__":
    raise SystemExit(main())
