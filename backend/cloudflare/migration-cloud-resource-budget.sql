-- Staged non-AI capacity ledger. Do not apply until an approved live adapter
-- provides verified window/limit records and durable dispatch reconciliation.
CREATE TABLE IF NOT EXISTS cloud_resource_budget (
    pool_id TEXT PRIMARY KEY,
    unit TEXT NOT NULL CHECK (unit IN ('requests', 'browser_seconds')),
    window_start_s INTEGER NOT NULL,
    window_end_s INTEGER NOT NULL,
    proof_expires_s INTEGER NOT NULL,
    hard_stop_verified INTEGER NOT NULL CHECK (hard_stop_verified IN (0, 1)),
    limit_units INTEGER NOT NULL CHECK (limit_units BETWEEN 0 AND 1000000000),
    proof_observed_s INTEGER NOT NULL DEFAULT 0 CHECK (proof_observed_s >= 0),
    admission_paused INTEGER NOT NULL DEFAULT 1 CHECK (admission_paused IN (0, 1)),
    admission_epoch INTEGER NOT NULL DEFAULT 0 CHECK (admission_epoch BETWEEN 0 AND 9007199254740991),
    compute_limit_mb_s INTEGER CHECK (compute_limit_mb_s BETWEEN 0 AND 360000000),
    CHECK (pool_id GLOB 'appwrite-org-*' OR compute_limit_mb_s IS NULL),
    CHECK (window_start_s >= 0 AND window_start_s < window_end_s),
    CHECK (window_start_s < proof_expires_s AND proof_expires_s <= window_end_s)
) STRICT;

CREATE TABLE IF NOT EXISTS cloud_resource_reservations (
    job_id TEXT PRIMARY KEY,
    pool_id TEXT NOT NULL,
    window_start_s INTEGER NOT NULL,
    node_id TEXT NOT NULL,
    units INTEGER NOT NULL CHECK (units BETWEEN 1 AND 1000000000),
    reserved_at_s INTEGER NOT NULL,
    admission_epoch INTEGER NOT NULL CHECK (admission_epoch BETWEEN 0 AND 9007199254740991),
    compute_mb_s INTEGER NOT NULL DEFAULT 0 CHECK (compute_mb_s BETWEEN 0 AND 360000000),
    cleanup_receipt_sha256 TEXT UNIQUE,
    cleanup_at_s INTEGER,
    dispatch_binding_sha256 TEXT CHECK (dispatch_binding_sha256 IS NULL OR (
        length(dispatch_binding_sha256) = 64 AND dispatch_binding_sha256 NOT GLOB '*[^0-9a-f]*')),
    dispatch_granted_at_s INTEGER CHECK (dispatch_granted_at_s IS NULL OR (
        dispatch_binding_sha256 IS NOT NULL AND dispatch_granted_at_s >= reserved_at_s)),
    CHECK (pool_id GLOB 'appwrite-org-*' OR compute_mb_s = 0),
    CHECK ((cleanup_receipt_sha256 IS NULL AND cleanup_at_s IS NULL)
        OR (cleanup_receipt_sha256 IS NOT NULL AND cleanup_at_s IS NOT NULL
            AND length(cleanup_receipt_sha256) = 64 AND cleanup_at_s >= reserved_at_s))
) STRICT;
CREATE INDEX IF NOT EXISTS cloud_resource_reservations_window
    ON cloud_resource_reservations (pool_id, window_start_s);
-- One outstanding session for a staged Browser Run account, even across UTC
-- rollover. Only a confirmed cleanup receipt removes the occupancy, not usage.
CREATE UNIQUE INDEX IF NOT EXISTS cloud_resource_browser_open
    ON cloud_resource_reservations (pool_id)
    WHERE pool_id GLOB 'cloudflare-browser-*' AND cleanup_receipt_sha256 IS NULL;
-- Last confirmed account cleanup paces the next launch across UTC rollover.
CREATE INDEX IF NOT EXISTS cloud_resource_cleanup_account
    ON cloud_resource_reservations (pool_id, cleanup_at_s)
    WHERE cleanup_at_s IS NOT NULL;
