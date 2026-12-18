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
    CHECK (window_start_s >= 0 AND window_start_s < window_end_s),
    CHECK (window_start_s < proof_expires_s AND proof_expires_s <= window_end_s)
) STRICT;

CREATE TABLE IF NOT EXISTS cloud_resource_reservations (
    job_id TEXT PRIMARY KEY,
    pool_id TEXT NOT NULL,
    window_start_s INTEGER NOT NULL,
    node_id TEXT NOT NULL,
    units INTEGER NOT NULL CHECK (units BETWEEN 1 AND 1000000000),
    reserved_at_s INTEGER NOT NULL
) STRICT;
CREATE INDEX IF NOT EXISTS cloud_resource_reservations_window
    ON cloud_resource_reservations (pool_id, window_start_s);
