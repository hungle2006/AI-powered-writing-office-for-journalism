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


def verify(raw, stamp, signature, env, now):
    secret = env.get("OFFICE_HARNESS_WAKE_KEY", "")
    require(env.get(BACKGROUND_FLAG) == "1" and env.get("VERCEL_ENV") == "production"
            and HEX.fullmatch(secret), "Background wake unavailable", 503)
    require(len(raw) <= MAX_BODY and re.fullmatch(r"[0-9]{10}", stamp) and HEX.fullmatch(signature)
            and abs(now - int(stamp)) <= MAX_DRIFT, "Invalid background wake", 403)
    material = (PROTOCOL + "\n" + stamp + "\n" + hashlib.sha256(raw).hexdigest()).encode("ascii")
    expected = hmac.new(bytes.fromhex(secret), material, hashlib.sha256).hexdigest()
    require(hmac.compare_digest(expected, signature), "Invalid background wake", 403)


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
        require(isinstance(task, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", task)
                and type(item["version"]) is int and 1 <= item["version"] <= 2**53-1
                and isinstance(item["input_sha256"], str) and HEX.fullmatch(item["input_sha256"]),
                "Invalid background candidate")
        require((wid, task) not in keys, "Duplicate candidate")
        keys.add((wid, task))
    out = []
    for item in candidates:
        def scoped(op, **data):
            return bridge("harness_background_scope", owner_id=owner, candidate=item, operation=op, data=data)
        try:
            out.append(execute_background(owner, item, scoped, env, clock, account))
        except (EngineProblem, account.Problem) as error:
            if error.status not in (404, 409):
                raise
            out.append({"status": "held", "dispatched": False})
    return {"results": out}
