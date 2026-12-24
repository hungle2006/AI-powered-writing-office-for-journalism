"""Exact, immutable background model capsules. This module grants no authority.

Only the existing authenticated preview can compile a capsule. At wake time the
payload is read from the scoped durable grant, never reconstructed from a goal,
new memory or a model proposal. Both runtime flags default off.
"""
import hashlib
import json
from pathlib import Path

import token_policy
from harness_tool_advice import TASK as ADVICE_TASK
from harness_contract import digest, encoded, require, task_identifier

FLAG = "OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED"
_FILE_SHA_CACHE = {}
SCHEMA = "office.harness-background-model.v1"
MAX_CAPSULE_BYTES = 64000


def account_fingerprint(payload):
    # AccountAI's ledger uses default JSON spacing, unlike Harness's compact
    # digest. Persist the exact value rather than guessing across runtimes.
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


def eligible(node, spec, advising=False):
    route = spec.get("route") or {}
    return (node.get("kind") == "model" and not advising and not spec.get("memory_ids")
            and route.get("auto") is False and route.get("fallback") is None
            and isinstance(route.get("primary"), dict))


def policy(payload, assisted, account):
    """Seal existing wire semantics and output allowance; never lower either."""
    require(payload.get("mode") == "task" and payload.get("auto") is False
            and payload.get("fallback") is None, "Background model needs one exact primary", 409)
    slot = payload["primary"]
    system = account.live_ai.system_prompt(payload["role"])
    ceiling, budget = token_policy.harness_output_budget(
        slot["provider"], slot["model"], payload["role"], payload["task"], "task", assisted)
    def _cached_sha(fp):
        p = Path(fp)
        st = p.stat()
        key = (str(p), st.st_mtime_ns, st.st_size)
        hit = _FILE_SHA_CACHE.get(key)
        if hit is None:
            hit = hashlib.sha256(p.read_bytes()).hexdigest()
            _FILE_SHA_CACHE[key] = hit
        return hit
    code = {
        "account_gateway_sha256": _cached_sha(account.__file__),
        "provider_adapter_sha256": _cached_sha(account.live_ai.__file__),
        "token_policy_sha256": _cached_sha(token_policy.__file__),
        "output_policy": budget,
    }
    system_bytes = len(system.encode("utf-8"))
    return {"schema": SCHEMA, "harness_assisted": assisted,
            "max_output_tokens": ceiling, "system_prompt_utf8_bytes": system_bytes,
            "reserved_tokens": len(payload["task"].encode("utf-8")) + system_bytes + ceiling + 256,
            "system_prompt_sha256": hashlib.sha256(system.encode("utf-8")).hexdigest(),
            "policy_sha256": digest(code)}


def validate(owner, candidate, preview, workflow, account):
    """Check a trusted scoped receipt without rebuilding its approved prompt."""
    require(isinstance(preview, dict) and len(encoded([owner, preview]).encode()) <= MAX_CAPSULE_BYTES
            and digest([owner, preview]) == candidate["input_sha256"], "Background capsule changed", 409)
    require(workflow.get("workflow_id") == candidate["workflow_id"]
            and workflow.get("control") == "queued"
            and not (workflow.get("execution_policy") or {}).get("expired"),
            "Background workflow is held", 409)
    node = next((n for n in workflow["nodes"] if n["task_id"] == candidate["task_id"]), None)
    require(node is not None and node["state"] == "waiting_approval"
            and node["version"] == candidate["version"] and node.get("attempts") == 0
            and node.get("input_sha256") == candidate["input_sha256"], "Background task changed", 409)
    spec = node["input"]
    require(eligible(node, spec) and spec.get("id") != ADVICE_TASK,
            "Task is not eligible for background inference", 409)
    payload = preview.get("payload")
    require(isinstance(payload, dict) and set(payload) == {
                "role", "mode", "task", "free", "consent", "save_history", "vault_owner",
                "vault_revision", "primary", "fallback", "auto"}
            and preview.get("workflow_id") == workflow["workflow_id"]
            and preview.get("task_id") == node["task_id"] and preview.get("request_id") == node["request_id"]
            and preview.get("agent_id") == node["role"] and preview.get("kind") == "model"
            and preview.get("tool") is None and preview.get("parameters") == {}
            and preview.get("project_revision") == workflow["project_revision"]
            and payload.get("role") == node["role"] and payload.get("vault_owner") == owner
            and payload.get("vault_revision") == spec["route"]["revision"]
            and payload.get("primary") == spec["route"]["primary"]
            and payload.get("save_history") is True and payload.get("consent") is True
            and payload.get("free") is True, "Background payload identity changed", 409)
    require(preview.get("background_model_account_fingerprint") == account_fingerprint(payload),
            "Background ledger payload changed", 409)
    context = preview.get("context")
    require(isinstance(context, dict) and isinstance(context.get("project"), dict),
            "Invalid background context", 409)
    require(context.get("selected_memory") == [] and context.get("agent_id") == node["role"]
            and context.get("goal") == workflow["goal"]
            and context.get("project", {}).get("id") == workflow["project_id"]
            and context.get("project", {}).get("revision") == workflow["project_revision"],
            "Background context scope changed", 409)
    deps = context.get("dependencies")
    require(isinstance(deps, list) and len(deps) == len(spec["deps"])
            and all(isinstance(d, dict) and task_identifier(d.get("task_id")) for d in deps)
            and {d["task_id"] for d in deps} == set(spec["deps"]),
            "Background dependencies changed", 409)
    nodes = {n["task_id"]: n for n in workflow["nodes"]}
    for dep in deps:
        current = nodes.get(dep["task_id"])
        require(current is not None and current["state"] == "completed"
                and isinstance(current.get("result"), dict)
                and dep.get("result_sha256") == digest(current["result"])
                and dep.get("result") == current["result"], "Background dependency changed", 409)
    assisted = (workflow.get("execution_policy") or {}).get("mode") == "assisted"
    require(preview.get("background_model_policy") == policy(payload, assisted, account),
            "Background model wire policy changed; approve a fresh preview", 409)
    citations = preview.get("background_model_citations")
    require(isinstance(citations, dict) and set(citations) == {"mode", "ids"}
            and citations["mode"] in ("none", "indexed", "selected")
            and isinstance(citations["ids"], list)
            and all(isinstance(x, str) for x in citations["ids"])
            and citations["ids"] == sorted(set(citations["ids"]))
            and (citations["mode"] != "none" or not citations["ids"]),
            "Background citation policy changed", 409)
    return node, payload, assisted, citations
