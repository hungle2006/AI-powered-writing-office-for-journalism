-- Additive, no change to existing ledger, vault or drafts.
CREATE TABLE IF NOT EXISTS ai_workflows (
 owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 workflow_id TEXT NOT NULL,
 goal TEXT NOT NULL CHECK(length(goal) BETWEEN 1 AND 1500),
 plan_json TEXT NOT NULL CHECK(length(plan_json) BETWEEN 2 AND 18000 AND json_valid(plan_json)),
 created_at INTEGER NOT NULL,
 PRIMARY KEY(owner_id,workflow_id)
);
CREATE INDEX IF NOT EXISTS ai_workflows_owner_created ON ai_workflows(owner_id,created_at DESC);
