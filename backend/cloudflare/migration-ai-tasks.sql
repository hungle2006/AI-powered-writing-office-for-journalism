-- Additive. Requires migration-ai-ledger.sql; do not apply to live D1 without acceptance.
CREATE TABLE IF NOT EXISTS ai_task_records(
 owner_id TEXT NOT NULL, request_id TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN('atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris')),
 prompt TEXT NOT NULL CHECK(length(prompt) BETWEEN 1 AND 6000),
 draft TEXT CHECK(draft IS NULL OR length(draft) BETWEEN 1 AND 12000),
 provider TEXT, model TEXT, finished_at INTEGER,
 PRIMARY KEY(owner_id,request_id),
 FOREIGN KEY(owner_id,request_id) REFERENCES ai_request_ledger(owner_id,request_id) ON DELETE CASCADE
);
