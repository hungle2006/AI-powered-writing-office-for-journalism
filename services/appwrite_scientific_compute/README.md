# Appwrite scientific statistics pilot (staged, not deployed)

This is a narrow parity function rather than another Statistical Engine or queue. It executes **ten built-in, synthetic fixtures only**; it cannot receive datasets, manuscripts, upload bodies, URLs, secrets other than its dedicated signing key, or user identifiers. Production continues to compute locally. No Appwrite database, filesystem persistence, outbound call, model, schedule, or automatic retry is used by this pilot.

## Verify and package offline

From the repository root:

    python -m unittest discover -s services/appwrite_scientific_compute -v
    python services/appwrite_scientific_compute/build_package.py /tmp/office-stats-fixture.tar.gz

The deterministic archive uses an exact allowlist of canonical checkout modules, copied only into the build artifact. No duplicate statistics sources or dependency install. The script prints the archive SHA-256 and refuses to replace a file. Use `main.py` with [Appwrite's Python Function context contract](https://appwrite.io/docs/products/functions/develop), Python 3.12.

## Required gates before a private synthetic pilot

1. Use only the already-connected Primary project after verifying the project is Free and has hard-stop behavior. No cross-account allocation. [Free limits](https://appwrite.io/docs/advanced/billing/free) stop execution at the plan limit; builds also consume the [compute allowance](https://appwrite.io/docs/advanced/billing/compute).
2. Keep client execution permissions, function key scopes, triggers and public domains empty; keep logs off. No VCS access is necessary for an exact signed archive. Stage disabled and upload with activation off. The one observed free execution option is `s-0.5vcpu-512mb`; timeout must be bounded.
3. The Function also defaults off in code. Set `OFFICE_APPWRITE_STATS_FIXTURE_ENABLED=1` only after gate review with a unique 32-byte `OFFICE_APPWRITE_STATS_FIXTURE_KEY` (lowercase hex in secret storage). Never place the actual key in source or chat. Platform server credentials, if needed, must be server-only and allow only invocation of the approved fixture resource; do not grant durable execution scopes if the deployment cannot enforce that constraint.
4. For an explicitly approved probe, the only route is `POST /v1/parity` with no query. It accepts exactly `protocol` (`office.stats.fixture.v1`), `fixture` (one allowlisted key), `requestId` (32 lowercase hex), and `inputSha256` (canonical SHA-256 of that built-in fixture). It requires `x-office-fixture-timestamp` (Unix seconds within ±60 seconds) and `x-office-fixture-signature` (HMAC-SHA256 over protocol, method, path, timestamp separated by newlines, a final newline, then exact body bytes). The result receipt includes request ID, input hash, canonical result hash and the canonical result. The bridge must reserve once before sending, compare exact hashes and local results afterward, and hold unclear outcomes. The stateless pilot does **not** implement durable replay tracking; request IDs alone are not an idempotency claim.
5. Keep out of Production routing until single-dispatch, staged Appwrite build, real controlled fixture execution, measured parity, error/warm/cold evidence, spend and rollback are independently verified. This package does not enable Appwrite or replace owner approval for real dataset processing.
