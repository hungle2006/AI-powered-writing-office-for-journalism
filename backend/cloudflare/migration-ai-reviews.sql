-- Additive, after ledger and tasks. Never apply to serving D1 without acceptance.
CREATE TABLE IF NOT EXISTS ai_task_reviews(
 owner_id TEXT NOT NULL, request_id TEXT NOT NULL,
 draft_sha256 TEXT NOT NULL CHECK(length(draft_sha256)=64),
 decision TEXT NOT NULL CHECK(decision IN('approved','rejected','revision_requested')),
 decided_at INTEGER NOT NULL,
 PRIMARY KEY(owner_id,request_id),
 FOREIGN KEY(owner_id,request_id) REFERENCES ai_task_records(owner_id,request_id) ON DELETE CASCADE
);
