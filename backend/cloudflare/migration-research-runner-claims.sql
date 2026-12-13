-- Durable short dispatch guard; never store input, ticket, result or upstream credentials.
CREATE TABLE IF NOT EXISTS research_runner_claims (
  owner_id TEXT PRIMARY KEY NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at INTEGER NOT NULL CHECK (expires_at > 0)
);
