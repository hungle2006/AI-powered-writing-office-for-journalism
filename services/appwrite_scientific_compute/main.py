"""Synthetic-only parity seam for Appwrite's Python 3.12 runtime. Disabled by default."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys
import time

# Open Runtimes imports function.main; our copied engine uses absolute imports.
sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))
from office_canonical_json import sha256, utf8
from scientific_runtime import EngineProblem, run

PROTOCOL = "office.stats.fixture.v1"
ROUTE = "/v1/parity"
MAX_REQUEST_BYTES = 512
MAX_RESULT_BYTES = 8192
SIGNATURE = re.compile(r"[0-9a-f]{64}")
STAMP = re.compile(r"[0-9]{10}")
RECEIPT = re.compile(r"[0-9a-f]{32}")
PAIRED = {"values": [2, 4, 7, 12], "paired_values": [3, 5, 7, 10]}
FIXTURES = {
    name: {"label": label, "parameters": {"method": name, **parameters}}
    for name, label, parameters in (
        ("descriptive", "Mô tả mẫu nhỏ", {"values": [1, 2, 2, 8], "include_variance": True}),
        ("pearson", "Tương quan Pearson", PAIRED),
        ("spearman", "Tương quan hạng có đồng hạng", PAIRED),
        ("fisher_exact", "Bảng tần số hai nhóm", {"groups": [[1, 9], [11, 3]]}),
        ("cohen_d", "Chênh lệch giữa hai nhóm", PAIRED),
        ("mann_whitney_u", "Kiểm định Mann–Whitney", PAIRED),
        ("wilcoxon_signed_rank", "Kiểm định Wilcoxon có cặp trùng", PAIRED),
        ("holm", "Hiệu chỉnh Holm", {"values": [0.01, 0.04, 0.04, 0.2]}),
        ("benjamini_hochberg", "Hiệu chỉnh Benjamini–Hochberg", {"values": [0.01, 0.04, 0.04, 0.2]}),
        ("normal_z_power_one_sample", "Công suất dự kiến hai phía", {
            "planned_sample_size": 35, "standardized_effect": 0.4, "alpha": 0.05,
        }),
    )
}
RESPONSE_HEADERS = {"cache-control": "no-store"}


def signed_bytes(stamp, raw):
    return (PROTOCOL + "\nPOST\n" + ROUTE + "\n" + stamp + "\n").encode("ascii") + raw


def unique_object(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate keys")
    return result


def handle(method, path, query, headers, raw, *, env, now):
    if method != "POST" or path != ROUTE or query:
        return 404, {"error": "not_found"}
    key = env.get("OFFICE_APPWRITE_STATS_FIXTURE_KEY", "")
    if env.get("OFFICE_APPWRITE_STATS_FIXTURE_ENABLED") != "1" or not SIGNATURE.fullmatch(key):
        return 503, {"error": "fixture_disabled"}
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_REQUEST_BYTES:
        return 413, {"error": "invalid_body_size"}
    if headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        return 415, {"error": "invalid_content_type"}
    stamp = headers.get("x-office-fixture-timestamp", "")
    provided = headers.get("x-office-fixture-signature", "")
    if not STAMP.fullmatch(stamp) or abs(now - int(stamp)) > 60 or not SIGNATURE.fullmatch(provided):
        return 401, {"error": "invalid_signature"}
    expected = hmac.new(bytes.fromhex(key), signed_bytes(stamp, raw), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided, expected):
        return 401, {"error": "invalid_signature"}
    try:
        body = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        return 400, {"error": "invalid_fixture"}
    if not isinstance(body, dict) or set(body) != {"protocol", "fixture", "requestId", "inputSha256"}:
        return 400, {"error": "invalid_fixture"}
    protocol, name, receipt, input_hash = (body[k] for k in ("protocol", "fixture", "requestId", "inputSha256"))
    if (
        protocol != PROTOCOL or not isinstance(name, str) or name not in FIXTURES
        or not isinstance(receipt, str) or not RECEIPT.fullmatch(receipt)
    ):
        return 400, {"error": "invalid_fixture"}
    fixture = FIXTURES[name]
    if input_hash != sha256(fixture):
        return 409, {"error": "input_hash_mismatch"}
    try:
        result = run({"revision": None}, {"operation": "statistics", "parameters": fixture["parameters"]}, env={})
        response = {
            "protocol": PROTOCOL, "scope": "synthetic_fixture_only", "fixture": name, "requestId": receipt,
            "label": fixture["label"], "inputSha256": input_hash, "resultSha256": sha256(result), "result": result,
        }
        if len(utf8(response)) > MAX_RESULT_BYTES:
            return 503, {"error": "unverified_result"}
        return 200, response
    except (EngineProblem, ValueError, TypeError, ArithmeticError, RuntimeError):
        return 503, {"error": "unverified_result"}


def main(context):
    # Use the exact byte representation supplied by Open Runtimes, not parsed JSON.
    request = context.req
    status, payload = handle(
        request.method, request.path, request.query_string, request.headers, request.body_binary,
        env=os.environ, now=int(time.time()),
    )
    return context.res.json(payload, status, RESPONSE_HEADERS)
