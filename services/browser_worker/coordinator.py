"""Northflank Free: bounded, stateless validation of a fixed Modal layout receipt.

Cloudflare retains queue/state ownership. No browser, provider call, job trigger,
user payload, or credential forwarding exists in this service.
"""
import asyncio
import json
import os
import secrets

from fastapi import FastAPI, HTTPException, Request
import uvicorn

MAX_BODY = 2048
SCHEMA = "office.browser.layout-smoke.v1"
EXPECTED = {
    "schema": SCHEMA,
    "rows": [
        {"width": width, "horizontal_overflow": False,
         "heading_visible": True, "button_visible": True}
        for width in (390, 1280)
    ],
    "network_used": False,
    "ai_calls": 0,
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def unique_fields(fields):
    result = {}
    for name, value in fields:
        if name in result:
            raise ValueError("Duplicate field")
        result[name] = value
    return result


def create_app(key=""):
    configured = (len(key) >= 32 and key.isascii() and key.isprintable()
                  and not any(c.isspace() for c in key))
    expected_auth = ("Bearer " + key).encode()
    expected_receipt = canonical(EXPECTED)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    async def health():
        return {"ready": False, "busy": False, "role": "receipt-coordinator",
                "coordinator_ready": configured}

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok", "role": "receipt-coordinator"}

    @app.post("/browse")
    async def browse():
        raise HTTPException(503, "Live browsing disabled")

    @app.post("/validate-layout-receipt")
    async def validate(request: Request):
        if not configured:
            raise HTTPException(503, "Receipt coordinator not configured")
        if not secrets.compare_digest(request.headers.get("authorization", "").encode(), expected_auth):
            raise HTTPException(401, "Unauthorized")
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise HTTPException(415, "JSON required")
        length = request.headers.get("content-length")
        if length is not None:
            try:
                length = int(length)
            except ValueError:
                raise HTTPException(400, "Invalid content length") from None
            if not 0 <= length <= MAX_BODY:
                raise HTTPException(413, "Receipt too large")
        body = bytearray()
        try:
            async with asyncio.timeout(5):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > MAX_BODY:
                        raise HTTPException(413, "Receipt too large")
                    body.extend(chunk)
        except TimeoutError:
            raise HTTPException(408, "Receipt read timed out") from None
        try:
            value = json.loads(body, object_pairs_hook=unique_fields)
            valid = canonical(value) == expected_receipt
        except (ValueError, UnicodeError, RecursionError):
            raise HTTPException(400, "Invalid receipt JSON") from None
        if not valid:
            raise HTTPException(422, "Receipt does not match fixed layout contract")
        return {"schema": SCHEMA, "contract_valid": True, "provenance_verified": False}

    return app


app = create_app(os.environ.get("OFFICE_LAYOUT_RECEIPT_KEY", ""))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")),
                access_log=False, limit_concurrency=16, timeout_keep_alive=2)
