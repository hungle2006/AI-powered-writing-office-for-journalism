"""Pure consumer for a fixture receipt from the private synchronous execution API."""
import hashlib
import hmac
import json
import re

from main import FIXTURES, MAX_RESULT_BYTES, PROTOCOL, RECEIPT, ROUTE, SIGNATURE, unique_object
from office_canonical_json import sha256, utf8
from scientific_runtime import EngineProblem, run

MAX_EXECUTION_BYTES = 32 * 1024
MAX_SYNC_DURATION_S = 30
RESOURCE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,35}")
REQUEST_FIELDS = {"protocol", "fixture", "requestId", "inputSha256"}
RECEIPT_FIELDS = REQUEST_FIELDS | {"scope", "label", "resultSha256", "result"}


class UnverifiedReceipt(ValueError):
    """Hold this attempt; the caller must not retry or disclose the payload."""

    def __init__(self):
        super().__init__("unverified_appwrite_fixture_receipt")


def expect(condition):
    if not condition:
        raise UnverifiedReceipt()


def parse_object(raw, limit):
    expect(isinstance(raw, bytes) and 0 < len(raw) <= limit)
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    expect(type(value) is dict)
    return value


def verified_execution(raw, *, function_id, deployment_id, expected_request, max_duration_s):
    """Return only a locally verified receipt, or raise without network or retry.

    raw must come from the already authenticated Create Execution request, not
    arbitrary sources. The central caller binds one attempt and does not log
    provider envelopes. The time limit comes from the exact approved provider
    budget, not from the response or client. Measured duration is observation,
    not a billing receipt, refund, or authority to dispatch.
    """
    try:
        expect(type(max_duration_s) is int and 1 <= max_duration_s <= MAX_SYNC_DURATION_S)
        expect(all(isinstance(i, str) and RESOURCE_ID.fullmatch(i) for i in (function_id, deployment_id)))
        expect(type(expected_request) is dict and set(expected_request) == REQUEST_FIELDS)
        name, request_id = expected_request["fixture"], expected_request["requestId"]
        expect(expected_request["protocol"] == PROTOCOL and isinstance(name, str) and name in FIXTURES
               and isinstance(request_id, str) and RECEIPT.fullmatch(request_id))
        fixture = FIXTURES[name]
        expect(expected_request["inputSha256"] == sha256(fixture))

        execution = parse_object(raw, MAX_EXECUTION_BYTES)
        execution_id = execution.get("$id")
        expect(isinstance(execution_id, str) and RESOURCE_ID.fullmatch(execution_id))
        expect(execution.get("resourceType") == "functions" and execution.get("resourceId") == function_id
               and execution.get("deploymentId") == deployment_id and execution.get("trigger") == "http"
               and execution.get("requestPath") == ROUTE and execution.get("requestMethod") == "POST")
        status = execution.get("responseStatusCode")
        expect(execution.get("status") == "completed" and type(status) is int and status == 200)
        # The provider API specifies seconds. A successful body without a
        # bounded, finite duration does not satisfy the pilot contract.
        duration = execution.get("duration")
        expect(type(duration) in (int, float) and 0 <= duration <= max_duration_s)
        body = execution.get("responseBody")
        expect(isinstance(body, str) and 0 < len(body) <= MAX_RESULT_BYTES)
        receipt = parse_object(body.encode("utf-8"), MAX_RESULT_BYTES)
        expect(set(receipt) == RECEIPT_FIELDS and all(receipt[k] == expected_request[k] for k in REQUEST_FIELDS))
        expect(receipt["scope"] == "synthetic_fixture_only" and receipt["label"] == fixture["label"])
        expect(type(receipt["result"]) is dict)
        result_bytes = utf8(receipt["result"])
        result_hash = receipt["resultSha256"]
        expect(isinstance(result_hash, str) and SIGNATURE.fullmatch(result_hash)
               and hmac.compare_digest(result_hash, hashlib.sha256(result_bytes).hexdigest()))
        canonical = run({"revision": None}, {"operation": "statistics", "parameters": fixture["parameters"]}, env={})
        expect(result_bytes == utf8(canonical))
    except (ValueError, TypeError, RecursionError, ArithmeticError, EngineProblem):
        raise UnverifiedReceipt() from None
    return {"providerExecutionId": execution_id, "providerDurationSeconds": duration, "receipt": receipt}
