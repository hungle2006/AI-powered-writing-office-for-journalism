-- Additive; apply only after isolated acceptance and explicit rollout approval.
CREATE TABLE IF NOT EXISTS ai_role_vault(
 owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(role IN('atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris')),
 revision INTEGER NOT NULL CHECK(revision>=1),
 iv TEXT NOT NULL CHECK(length(iv)=24),
 ciphertext TEXT NOT NULL CHECK(length(ciphertext) BETWEEN 32 AND 20000),
 updated_at INTEGER NOT NULL,
 PRIMARY KEY(owner_id,role)
);
