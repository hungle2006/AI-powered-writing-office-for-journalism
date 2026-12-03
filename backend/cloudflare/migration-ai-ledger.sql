-- Additive migration, not applied to any deployed database by this commit.
CREATE TABLE IF NOT EXISTS ai_request_ledger(
 owner_id TEXT NOT NULL, request_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
 lease TEXT NOT NULL, created_at INTEGER NOT NULL,
 reserved INTEGER NOT NULL CHECK(reserved=2),
 status TEXT NOT NULL CHECK(status IN('reserved','completed','paused','failed','review')),
 PRIMARY KEY(owner_id,request_id)
);
CREATE INDEX IF NOT EXISTS ai_request_ledger_time ON ai_request_ledger(created_at);
CREATE INDEX IF NOT EXISTS ai_request_ledger_owner_time ON ai_request_ledger(owner_id,created_at);
