-- Additive schema matching serving Google/HMAC tables; no live application here.
CREATE TABLE IF NOT EXISTS office_google_accounts(user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, google_sub TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS office_google_sessions(token_hash TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,expires INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS office_google_sessions_expires ON office_google_sessions(expires);
CREATE TABLE IF NOT EXISTS office_hmac_nonces(nonce TEXT PRIMARY KEY,expires INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS office_hmac_nonces_expires ON office_hmac_nonces(expires);
CREATE TABLE IF NOT EXISTS office_agent_tasks(id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 prompt TEXT NOT NULL CHECK(length(prompt) BETWEEN 1 AND 4000), provider TEXT NOT NULL CHECK(provider IN ('workers-ai','openai')),
 state TEXT NOT NULL CHECK(state IN ('queued','running','completed','failed','interrupted')),
 output TEXT,error TEXT,model TEXT NOT NULL,created_at INTEGER NOT NULL,updated_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS office_agent_owner_time ON office_agent_tasks(owner_id,created_at DESC);
CREATE TABLE IF NOT EXISTS office_agent_events(event_id INTEGER PRIMARY KEY AUTOINCREMENT,task_id TEXT NOT NULL REFERENCES office_agent_tasks(id) ON DELETE CASCADE,state TEXT NOT NULL,created_at INTEGER NOT NULL);
