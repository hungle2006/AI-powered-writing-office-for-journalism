"""Verify and execute one bounded, signed Worker wake. Never uses browser credentials."""
import hashlib
import hmac
import re

from harness_contract import require, identifier
from harness_runtime import BACKGROUND_FLAG, execute_background
from scientific_runtime import EngineProblem

PROTOCOL = "office.harness-wake.v1"
MAX_BODY = 2048
MAX_DRIFT = 60
HEX = re.compile(r"[0-9a-f]{64}")
STAMP_RE = re.compile(r"[0-9]{10}")
TASK_RE = re.compile(r"[a-zA-Z0-9_-]{1,40}")
CHECKPOINT_READS = frozenset(("ai_workflow_runtime_get", "get", "ai_workflow_runtime_background_payload"))
TRANSIENT_BRIDGE_STATUS = frozenset((429, 502, 503))


class CheckpointUnavailable(Exception):
    def __init__(self, status, *, claim=False):
        self.status = status
        self.claim = claim


def verify(raw, stamp, signature, env, now, *, seen_signatures=None):
    secret = env.get("OFFICE_HARNESS_WAKE_KEY", "")
    require(env.get(BACKGROUND_FLAG) == "1" and env.get("VERCEL_ENV") == "production"
            and HEX.fullmatch(secret), "Background wake unavailable", 503)
    require(len(raw) <= MAX_BODY and STAMP_RE.fullmatch(stamp) and HEX.fullmatch(signature)
            and abs(now - int(stamp)) <= MAX_DRIFT, "Invalid background wake", 403)
    material = (PROTOCOL + "\n" + stamp + "\n" + hashlib.sha256(raw).hexdigest()).encode("ascii")
    expected = hmac.new(bytes.fromhex(secret), material, hashlib.sha256).hexdigest()
    require(hmac.compare_digest(expected, signature), "Invalid background wake", 403)
    if seen_signatures is not None:
        cutoff = now - MAX_DRIFT
        for k in [sig for sig, ts in seen_signatures.items() if ts < cutoff]:
            seen_signatures.pop(k, None)
        require(signature not in seen_signatures, "Replayed background wake", 403)
        seen_signatures[signature] = now


def run(message, bridge, env, clock, account):
    require(set(message) == {"action", "owner_id", "candidates"} and message["action"] == PROTOCOL,
            "Invalid background wake body")
    owner = identifier(message["owner_id"])
    candidates = message["candidates"]
    require(isinstance(candidates, list) and 1 <= len(candidates) <= 2, "Invalid background batch")
    keys = set()
    for item in candidates:
        require(isinstance(item, dict) and set(item) == {"workflow_id", "task_id", "version", "input_sha256"},
                "Invalid background candidate")
        wid = identifier(item["workflow_id"])
        task = item["task_id"]
        require(isinstance(task, str) and TASK_RE.fullmatch(task)
                and type(item["version"]) is int and 1 <= item["version"] <= 2**53-1
                and isinstance(item["input_sha256"], str) and HEX.fullmatch(item["input_sha256"]),
                "Invalid background candidate")
        require((wid, task) not in keys, "Duplicate candidate")
        keys.add((wid, task))
    out, unavailable = [], []
    for item in candidates:
        claim_requested = False

        def scoped(op, **data):
            nonlocal claim_requested
            if op == "ai_workflow_runtime_background_claim":
                claim_requested = True
            try:
                return bridge("harness_background_scope", owner_id=owner, candidate=item, operation=op, data=data)
            except (EngineProblem, account.Problem) as error:
                # A missing claim acknowledgment may mean the lease was written.
                # Hold that candidate without retrying or starting work. Other
                # approved candidates still pass their own independent claims.
                if error.status in TRANSIENT_BRIDGE_STATUS:
                    if op == "ai_workflow_runtime_background_claim":
                        raise CheckpointUnavailable(error.status, claim=True) from None
                    if not claim_requested and op in CHECKPOINT_READS:
                        raise CheckpointUnavailable(error.status) from None
                raise
        try:
            out.append(execute_background(owner, item, scoped, env, clock, account))
        except CheckpointUnavailable as error:
            unavailable.append(error)
            out.append({"status": "held", "dispatched": False})
        except (EngineProblem, account.Problem) as error:
            if error.status not in (404, 409):
                raise
            out.append({"status": "held", "dispatched": False})
    if unavailable and not any(result["dispatched"] for result in out):
        error = unavailable[0]
        message = ("Background claim acknowledgment unavailable" if error.claim
                   else "Background checkpoints unavailable")
        raise EngineProblem(error.status, message)
    return {"results": out}
