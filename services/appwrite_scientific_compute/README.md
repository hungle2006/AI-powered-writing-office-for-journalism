# Appwrite scientific statistics pilot (staged, not deployed)

This is a narrow parity function rather than another Statistical Engine or queue. It executes **ten built-in, synthetic fixtures only**; it cannot receive datasets, manuscripts, upload bodies, URLs, secrets other than its dedicated signing key, or user identifiers. Production continues to compute locally. No Appwrite database, filesystem persistence, outbound call, model, schedule, or automatic retry is used by this pilot.

## Verify and package offline

From the repository root:

    python -m unittest discover -s services/appwrite_scientific_compute -v
    python services/appwrite_scientific_compute/build_package.py /tmp/office-stats-fixture.tar.gz

The deterministic archive uses an exact allowlist of canonical checkout modules, copied only into the build artifact. No duplicate statistics sources or dependency install. The script prints the archive SHA-256 and refuses to replace a file. Use `main.py` with [Appwrite's Python Function context contract](https://appwrite.io/docs/products/functions/develop), Python 3.12.

The offline suite also runs the extracted archive in a fresh Python interpreter
without checkout imports or site packages. All ten signed fixtures go through
the packaged Function entrypoint; canonical bytes, source fixture and result
hashes, and `no-store` are compared against local results. The test rejects
network socket creation. For main `2450b472f20b55d0b8d72b3e69f3409bf6783b78`,
the local Python 3.12.16 build produced two byte-identical 17,953-byte
archives; SHA-256:
`702c6e83223eb15fdd3b0dbd4454e3cbe26b05b0ab5f3b18a01813e7a76e881e`.
This is package-level verification; it does not prove Appwrite execution,
forwarded headers, quota, or enablement.

## Required gates before a private synthetic pilot

1. Use only the already-connected Primary project after verifying the project is Free and has hard-stop behavior. No cross-account allocation. [Free limits](https://appwrite.io/docs/advanced/billing/free) stop execution at the plan limit; builds also consume the [compute allowance](https://appwrite.io/docs/advanced/billing/compute).
2. Keep client execution permissions, function key scopes, triggers and public domains empty; keep logs off. No VCS access is necessary for an exact signed archive. Stage disabled and upload with activation off. The one observed free execution option is `s-0.5vcpu-512mb`; timeout must be bounded.
3. The Function also defaults off in code. Set `OFFICE_APPWRITE_STATS_FIXTURE_ENABLED=1` only after gate review with a unique 32-byte `OFFICE_APPWRITE_STATS_FIXTURE_KEY` (lowercase hex in secret storage). Never place the actual key in source or chat. Platform server credentials, if needed, must be server-only and allow only invocation of the approved fixture resource; do not grant durable execution scopes if the deployment cannot enforce that constraint.
4. For an explicitly approved probe, the only route is `POST /v1/parity` with no query. It accepts exactly `protocol` (`office.stats.fixture.v1`), `fixture` (one allowlisted key), `requestId` (32 lowercase hex), and `inputSha256` (canonical SHA-256 of that built-in fixture). It requires `x-office-fixture-timestamp` (Unix seconds within ±60 seconds) and `x-office-fixture-signature` (HMAC-SHA256 over protocol, method, path, timestamp separated by newlines, a final newline, then exact body bytes). The result receipt includes request ID, input hash, canonical result hash and the canonical result. The bridge must reserve once before sending, compare exact hashes and local results afterward, and hold unclear outcomes. The stateless pilot does **not** implement durable replay tracking; request IDs alone are not an idempotency claim.
5. Keep out of Production routing until single-dispatch, staged Appwrite build, real controlled fixture execution, measured parity, error/warm/cold evidence, spend and rollback are independently verified. This package does not enable Appwrite or replace owner approval for real dataset processing.

## Private execution API and receipt verification

Use the [Create Execution server API](https://appwrite.io/docs/references/cloud/server-python/functions#createExecution) on the verified regional HTTPS API, not an auto-generated/custom function domain. Its REST resource is `POST /v1/functions/{functionId}/executions`. Supply the exact signed JSON text as `body` (not a nested JSON object); set `async: false`, `method: "POST"`, `path: "/v1/parity"` and the approved MIME and HMAC headers inside `headers`. The outer authenticated API request is different from the function's inner POST. Never include outer Appwrite credentials or owner data as inner headers. [Appwrite's API key scopes](https://appwrite.io/docs/partners/project/api-keys) are project-scoped; `execution.write` is not evidence of per-function restriction.

The [execution guide](https://appwrite.io/docs/products/functions/execute) documents a 30-second synchronous API timeout and states that response bodies are not saved for subsequent asynchronous reads. `verify_receipt.verified_execution` checks the bounded [execution envelope](https://appwrite.io/docs/references/cloud/models/execution) against pinned function and deployment IDs, exact inner method/path, and the completed HTTP 200 status. It verifies receipt scope and identity, compares the result hash, then compares canonical bytes against the local computation. No raw execution envelope, echoed request headers, or logs are returned by the verifier. The API's synchronous wrapper can include custom request headers; never put secrets other than the short-lived HMAC in inner headers and never log the wrapper.

A lost response or failed check leaves the outcome held: read metadata if available without starting another execution, and do not treat metadata as a result. No automatic retry, failover, publication, storage or new provider authorization follows a receipt. Actual regional forwarding of the signed bytes/custom headers, the wrapper shape, private unauthenticated rejection, pinned-digest install, and durable caller handling still require a controlled Appwrite pilot. CI only verifies the offline contract.

### Bounded execution duration

The [execution model](https://appwrite.io/docs/references/cloud/models/execution)
reports duration in seconds. The verifier requires that value to be finite,
non-negative and no larger than the trusted caller's exact approved timeout
(never above the 30-second synchronous ceiling). It returns only the
verified fixture, ID and duration, not headers, logs or the full envelope.
Duration is timing evidence only: it does not measure cost, issue/refund
capacity or prove that an execution was the only account-wide usage.
