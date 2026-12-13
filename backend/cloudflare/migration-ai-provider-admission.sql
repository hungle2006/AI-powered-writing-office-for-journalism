-- Optional shared provider budget. Owner/provider/model combines all credentials
-- and roles conservatively. No refunds for failed or unknown requests.
CREATE TABLE IF NOT EXISTS ai_provider_admissions(
 owner_id TEXT NOT NULL,request_id TEXT NOT NULL,provider TEXT NOT NULL,model TEXT NOT NULL,
 reserved_tokens INTEGER NOT NULL CHECK(reserved_tokens>0),created_at INTEGER NOT NULL,
 PRIMARY KEY(owner_id,request_id,provider,model)
);
CREATE INDEX IF NOT EXISTS ai_provider_admission_usage
 ON ai_provider_admissions(owner_id,provider,model,created_at);
