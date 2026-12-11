"""Local bounded research coordinator over the existing native index and Queue.

The caller authenticates its owner and presents the exact public-query plan
before calling start. This module neither dispatches an LLM nor crawls. It has
no route from provider-supplied strings to tool names, URLs, or the network.
"""
import hashlib
import hmac
import unicodedata
from urllib.parse import urlsplit

from services.local_engine.queue import encoded
from .research_evidence import verify_packets
from .tools import prepare_research

PLAN = "office.deep-research-plan.v1"
ROUND = "office.deep-research-round.v1"


def digest(value):
    return hashlib.sha256(encoded(value).encode("utf-8")).hexdigest()


def public_query(value):
    if not isinstance(value, str):
        raise ValueError("Public queries must be text")
    value = value.strip()
    if not 1 <= len(value) <= 180 or any(unicodedata.category(c).startswith("C") for c in value):
        raise ValueError("Invalid public query")
    return value


def prepare(public_queries, *, sources_per_round=2, min_origins=2):
    """Freeze the complete caller-provided query list; never derive it from private drafts."""
    if not isinstance(public_queries, (list, tuple)) or not 1 <= len(public_queries) <= 3:
        raise ValueError("Supply one to three reviewed public queries")
    queries = [public_query(q) for q in public_queries]
    if len({q.casefold() for q in queries}) != len(queries):
        raise ValueError("Duplicate public query")
    if (type(sources_per_round) is not int or not 1 <= sources_per_round <= 3
            or type(min_origins) is not int or not 1 <= min_origins <= 3):
        raise ValueError("Invalid source or origin budget")
    plan = {"schema":PLAN, "public_queries":queries, "sources_per_round":sources_per_round,
            "min_origins":min_origins, "scope":"local_public_index",
            "ai_calls_allowed":0, "crawl_allowed":False}
    return {"plan":plan, "approval_sha256":digest(plan)}


def start(queue, gateway, request_key, preview, approved_sha256):
    if not isinstance(preview, dict) or not isinstance(preview.get("plan"), dict):
        raise ValueError("Prepare a research plan first")
    plan = preview["plan"]
    rebuilt = prepare(plan.get("public_queries"), sources_per_round=plan.get("sources_per_round"),
                      min_origins=plan.get("min_origins"))
    if (rebuilt != preview or not isinstance(approved_sha256, str)
            or not hmac.compare_digest(rebuilt["approval_sha256"], approved_sha256)):
        raise PermissionError("Approve the exact public-query plan first")
    owner = gateway.verified_owner()
    tasks = []
    for i, query in enumerate(plan["public_queries"], 1):
        key = f"round-{i:02}"
        deps = [tasks[-1]["id"]] if tasks else []
        tasks.append({"id":key, "role":"sofia", "kind":"code", "deps":deps,
                      "input":{"schema":ROUND, "ordinal":i, "query":query, "plan":plan}})
    tasks.append({"id":"verify-report", "role":"sofia", "kind":"code", "deps":[tasks[-1]["id"]],
                  "input":{"schema":PLAN, "plan":plan, "approval_sha256":approved_sha256}})
    return queue.submit(owner, request_key, tasks)


def job_context(queue, owner, request_key):
    job = queue.find_request(owner, request_key)
    registered = queue.task_input(owner, job, "verify-report")
    plan = registered.get("plan")
    if registered.get("schema") != PLAN or not isinstance(plan, dict) or digest(plan) != registered.get("approval_sha256"):
        raise PermissionError("Research job unavailable")
    return job, plan


def packets_from(snapshot):
    return [task["checkpoint"]["packet_result"] for task in snapshot["tasks"]
            if task["id"].startswith("round-") and task["status"] == "completed"
            and task["checkpoint"].get("disposition") == "searched"]


def origin_count(sources):
    # Origin diversity is a stopping heuristic, never independent verification.
    return len({urlsplit(entry["url"]).hostname for entry in sources})


def build_report(verification, plan, snapshot):
    found = verification["sources"]
    origins = origin_count(found)
    conflicts = bool(verification["conflicts"])
    gap = origins < plan["min_origins"] or conflicts
    citations = "\n".join(f"- [{s['evidence_id']}]: {s['url']}" for s in found)
    note = "Retrieved source candidates only. Review the original excerpts before making any claim."
    if gap:
        note += " The approved search rounds did not resolve the coverage or version gap."
    return {"schema":"office.deep-research-result.v1", "status":"candidate",
            "stop_reason":("conflict_requires_review" if conflicts else
                           "query_budget_exhausted" if gap else "origin_target_met"),
            "gap_requires_review":gap, "rounds_searched":len(packets_from(snapshot)),
            "sources":found, "origin_count":origins, "ai_calls":0, "network_used":False,
            "claim_review":"required", "verification":verification,
            "text":note + ("\n" + citations if citations else "")}


def reopen(queue, gateway, request_key):
    owner = gateway.verified_owner()
    with queue.transaction(write=False):
        job, _ = job_context(queue, owner, request_key)
        result = queue.snapshot(owner, job)
        if result["status"] == "waiting_approval":
            result["review_sha256"] = queue.review_digest(owner, job)
        return result


def cancel(queue, gateway, request_key):
    owner = gateway.verified_owner()
    job, _ = job_context(queue, owner, request_key)
    return queue.cancel_code_job(owner, job)


def advance(queue, gateway, engine, request_key):
    """Run at most one deterministic stage. Paused work does not auto-resume."""
    owner = gateway.verified_owner()
    job, plan = job_context(queue, owner, request_key)
    claim = queue.claim(owner, job)
    if not claim:
        return reopen(queue, gateway, request_key)
    state = "completed"
    try:
        snapshot = queue.snapshot(owner, job)
        packet_results = packets_from(snapshot)
        verification = verify_packets(packet_results, read_source=engine.read)
        if claim["id"] == "verify-report":
            checkpoint = build_report(verification, plan, snapshot)
        else:
            entry = claim["input"]
            index = entry["ordinal"]
            if (entry["schema"] != ROUND or entry["plan"] != plan or not 1 <= index <= len(plan["public_queries"])
                    or entry["query"] != plan["public_queries"][index-1] or claim["id"] != f"round-{index:02}"):
                raise ValueError("Stage does not match the approved plan")
            if not verification["conflicts"] and origin_count(verification["sources"]) >= plan["min_origins"]:
                checkpoint = {"disposition":"skipped", "reason":"origin_target_met", "ai_calls":0}
            else:
                packet = prepare_research(engine, entry["query"], plan["sources_per_round"])
                verify_packets([packet], read_source=engine.read)
                checkpoint = {"disposition":"searched", "packet_result":packet, "ai_calls":0}
    except Exception:
        checkpoint = {"status":"manual_review", "reason":"evidence_or_stage_unavailable", "ai_calls":0}
        state = "paused"
    try:
        queue.save(owner, job, claim["id"], claim["lease"], checkpoint, status=state)
    except PermissionError:
        if queue.snapshot(owner, job)["status"] != "cancelled":
            raise
    return reopen(queue, gateway, request_key)
