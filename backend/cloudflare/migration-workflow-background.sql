-- P1-B stores consent alongside the authoritative workflow node, not a second queue.
CREATE TABLE IF NOT EXISTS ai_workflow_background_grants(
 owner_id TEXT NOT NULL,
 workflow_id TEXT NOT NULL,
 task_id TEXT NOT NULL,
 node_version INTEGER NOT NULL CHECK(node_version > 0),
 job_version INTEGER NOT NULL CHECK(job_version > 0),
 input_sha256 TEXT NOT NULL CHECK(length(input_sha256) = 64),
 approved_at INTEGER NOT NULL,
 expires_at INTEGER NOT NULL CHECK(expires_at > approved_at),
 PRIMARY KEY(owner_id,workflow_id,task_id),
 FOREIGN KEY(owner_id,workflow_id,task_id)
   REFERENCES ai_workflow_runtime_nodes(owner_id,workflow_id,task_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS workflow_background_live
 ON ai_workflow_background_grants(owner_id,expires_at);
