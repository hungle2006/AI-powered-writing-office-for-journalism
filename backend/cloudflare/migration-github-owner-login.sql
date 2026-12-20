-- Optional separate provider sessions. Never changes Google sessions or project ownership.
CREATE TABLE IF NOT EXISTS office_github_sessions(
 token_hash TEXT PRIMARY KEY,
 user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 github_id TEXT NOT NULL,
 policy_epoch TEXT NOT NULL,
 expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS office_github_sessions_expires ON office_github_sessions(expires);
