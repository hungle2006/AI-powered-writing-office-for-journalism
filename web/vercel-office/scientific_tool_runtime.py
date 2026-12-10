"""Exact-plan executor for the existing seven Scientific Runtime operations.

In-process only. The embedding application must verify owner access and present
the complete call plan. Do not attach this non-durable dispatcher to HTTP or
provider tool calls until durable reservations and authenticated review exist.
"""
import hashlib
import hmac
import json
import re

from scientific_runtime import bounded, run

KEYS = {
    "search": frozenset({"query", "limit"}),
    "evidence": frozenset({"query"}),
    "citation": frozenset({"doi"}),
    "statistics": frozenset({"method", "values", "paired_values", "groups"}),
    "knowledge": frozenset({"query"}),
    "review": frozenset(),
    "publication": frozenset({"format"}),
}
NETWORK = {"search": "query", "citation": "doi"}
NEEDS_INPUT = {"search": "query", "evidence": "query", "citation": "doi", "knowledge": "query"}
PUBLICATION = frozenset({"markdown", "docx", "html", "latex", "pdf"})


def sealed(value, cap=240_000):
    blob = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(blob.encode("utf-8")) > cap:
        raise ValueError("Scientific plan exceeds its transfer budget")
    return blob


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def project_seal(project):
    if not isinstance(project, dict) or type(project.get("revision")) is not int or project["revision"] < 1:
        raise ValueError("A saved project revision is required")
    if not isinstance(project.get("id"), str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,80}", project["id"]):
        raise ValueError("A saved project ID is required")
    return digest(sealed({"id":project["id"],"revision":project["revision"],
                          "sources":project.get("sources", []),"draft":project.get("draft","")}, 600_000))


def prepare(project, proposals):
    """Turn strict operation suggestions into a preview, not approval or execution."""
    if not isinstance(proposals, list) or not 1 <= len(proposals) <= 7:
        raise ValueError("Approve one to seven explicit operations")
    snapshot = project_seal(project)
    calls = []
    for item in proposals:
        if not isinstance(item, dict) or set(item) != {"operation", "parameters"}:
            raise ValueError("Invalid operation proposal")
        name, params = item["operation"], item["parameters"]
        if (not isinstance(name, str) or name not in KEYS or not isinstance(params, dict)
                or not set(params) <= KEYS[name]
                or (name in NEEDS_INPUT and NEEDS_INPUT[name] not in params)):
            raise ValueError("Unsupported operation or parameter")
        if name in NEEDS_INPUT:
            bounded(params[NEEDS_INPUT[name]], 255 if name=="citation" else 180)
        if name == "publication" and (not isinstance(params.get("format","markdown"), str)
                                      or params.get("format","markdown") not in PUBLICATION):
            raise ValueError("Unsupported draft format")
        calls.append({"operation":name,"parameters":json.loads(sealed(params, 30_000)),
                      "disclosure":"exact_public_value" if name in NETWORK else "none"})
    if len({sealed(call) for call in calls}) != len(calls):
        raise ValueError("Duplicate scientific tool call")
    plan = {"schema":"office.scientific-tool-plan.v1", "project_id":project["id"],
            "project_revision":project["revision"], "snapshot_sha256":snapshot,
            "calls":calls, "automatic_retry":False, "model_calls":0}
    return {"plan":plan, "approval_sha256":digest(sealed(plan))}


class Runtime:
    def __init__(self, project, preview, approved_sha256):
        if not isinstance(preview, dict) or set(preview) != {"plan", "approval_sha256"} or not isinstance(preview["plan"], dict):
            raise ValueError("Prepare the exact tool plan first")
        calls = preview["plan"].get("calls")
        if not isinstance(calls, list) or any(not isinstance(c,dict) for c in calls):
            raise ValueError("Invalid tool plan")
        recomputed = prepare(project, [{"operation":c.get("operation"),"parameters":c.get("parameters")} for c in calls])
        if (preview != recomputed or not isinstance(approved_sha256, str)
                or not hmac.compare_digest(recomputed["approval_sha256"], approved_sha256)):
            raise PermissionError("Review and approve the exact tool plan")
        self._plan = json.loads(sealed(recomputed["plan"]))
        self._next = 0
        self._failed = False

    def run_next(self, project):
        if self._failed or self._next >= len(self._plan["calls"]):
            raise PermissionError("Tool plan already finished or stopped")
        if project_seal(project) != self._plan["snapshot_sha256"]:
            self._failed = True
            raise PermissionError("Project changed; prepare and approve a new plan")
        approved = self._plan["calls"][self._next]
        self._next += 1   # Reserve before external requests. Never re-run a failed attempt.
        op, params = approved["operation"], dict(approved["parameters"])
        if op in NETWORK:
            params["approved_public_value"] = params[NETWORK[op]].strip()
        try:
            return run(project, {"operation":op, "parameters":params})
        except Exception:
            self._failed = True
            raise
