-- Additive isolated smoke-test ledger. Do not apply without D1 acceptance.
CREATE TABLE IF NOT EXISTS ai_connection_tests(
 owner_id TEXT NOT NULL, request_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
 lease TEXT NOT NULL, created_at INTEGER NOT NULL,
 status TEXT NOT NULL CHECK(status IN('reserved','completed','paused','failed','review')),
 PRIMARY KEY(owner_id,request_id)
);
CREATE INDEX IF NOT EXISTS ai_connection_tests_time ON ai_connection_tests(created_at);
CREATE INDEX IF NOT EXISTS ai_connection_tests_owner_time ON ai_connection_tests(owner_id,created_at);
