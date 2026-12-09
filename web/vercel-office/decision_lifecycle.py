"""Shared one-shot advisory lifecycle for explicitly approved external decisions.

Provider-specific authorization, request validation, wire format, response
validation and error wording remain in their own adapters. Clef intentionally
uses a different ledger in the isolated Second Worker.
"""
import hashlib
import json
import secrets
from urllib.error import HTTPError


def run_reserved(*, bridge, token, owner, request_id, goal, namespace, model,
                 recheck, invoke, on_http_error, on_failure, on_denied,
                 on_ledger_failure):
    fingerprint = hashlib.sha256(json.dumps(
        [namespace, owner, model, goal], ensure_ascii=True
    ).encode()).hexdigest()
    args = {
        "token_hash": token,
        "request_id": request_id,
        "fingerprint": fingerprint,
        "lease": secrets.token_hex(32),
    }
    reservation = bridge("ai_quota_reserve", **args)
    if reservation.get("granted") is not True:
        return on_denied()

    terminal = "review"
    provider_calls = 0
    try:
        # Revalidate approval immediately before the single external call.
        if not recheck():
            raise ValueError("approval changed")
        provider_calls += 1
        result = invoke()
        if result.get("status") == "ready":
            terminal = "completed"
    except HTTPError as error:
        code = error.code
        error.close()
        result = on_http_error(code)
    except Exception:
        result = on_failure()

    try:
        finished = bridge("ai_quota_finish", **args, status=terminal)
        if finished.get("status") != terminal:
            raise ValueError("unconfirmed")
    except Exception:
        return on_ledger_failure()

    return {**result, "request_id": request_id, "recorded": True, "providerCalls": provider_calls}


def workflow_state(workflow):
    """Read-only projection of the existing fenced ledger, never a second state."""
    stages=workflow.get('stages',[]) if isinstance(workflow,dict) else []
    if not stages:return {'state':'pending','authority':'existing_workflow_ledger'}
    if any(s.get('status')=='failed' for s in stages):state='failed'
    elif any(s.get('status')=='review' or s.get('decision') in ('rejected','revision_requested') for s in stages):state='needs_review'
    elif any(s.get('status')=='paused' for s in stages):state='warning'
    elif any(s.get('status')=='reserved' for s in stages):state='running'
    elif all(s.get('status')=='completed' and s.get('has_draft') for s in stages):state='completed'
    else:state='ready'
    return {'state':state,'authority':'existing_workflow_ledger',
            'runningConfirmed':False,'note':'Reserved means awaiting recorded outcome; it does not prove active model computation.'}
