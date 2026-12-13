-- Optional exact model consent; disabled until both service flags are configured.
-- Extends the existing workflow/grant/ledger, never a second queue or a vault.
CREATE TABLE IF NOT EXISTS ai_workflow_background_model_payloads(
 owner_id TEXT NOT NULL,workflow_id TEXT NOT NULL,task_id TEXT NOT NULL,
 node_version INTEGER NOT NULL,input_sha256 TEXT NOT NULL,
 consent_json TEXT NOT NULL CHECK(json_valid(consent_json)),
 payload_fingerprint TEXT NOT NULL,provider TEXT NOT NULL,model TEXT NOT NULL,
 vault_revision INTEGER NOT NULL,reserved_tokens INTEGER NOT NULL CHECK(reserved_tokens>0),
 PRIMARY KEY(owner_id,workflow_id,task_id),
 FOREIGN KEY(owner_id,workflow_id,task_id)
  REFERENCES ai_workflow_background_grants(owner_id,workflow_id,task_id) ON DELETE CASCADE
);
