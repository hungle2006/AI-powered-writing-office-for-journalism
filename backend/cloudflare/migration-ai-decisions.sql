-- Additive owner-scoped advisory snapshots. Existing workflow ledger remains
-- authoritative for execution. No user goal, provider key or raw model output.
CREATE TABLE IF NOT EXISTS ai_decisions (
 owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 request_id TEXT NOT NULL,
 project_id TEXT NOT NULL DEFAULT '',
 workflow_id TEXT,
 fingerprint TEXT NOT NULL,
 schema_version TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('analyzing','ready','needs_review','failed')),
 result_json TEXT,
 created_at INTEGER NOT NULL,
 expires_at INTEGER NOT NULL,
 PRIMARY KEY(owner_id,request_id)
);
CREATE INDEX IF NOT EXISTS ai_decisions_cache ON ai_decisions(owner_id,project_id,fingerprint,expires_at);
