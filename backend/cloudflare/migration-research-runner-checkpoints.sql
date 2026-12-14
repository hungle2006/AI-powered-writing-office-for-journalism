-- One recoverable dispatch receipt per owner. This is not a new queue or
-- execution lock; research_runner_claims remains the dispatch authority.
-- Store neither query text nor a signed ticket, document, result or credentials.
CREATE TABLE IF NOT EXISTS research_runner_checkpoints (
  owner_id TEXT PRIMARY KEY NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  attempt_id TEXT NOT NULL CHECK (length(attempt_id) = 64 AND attempt_id NOT GLOB '*[^0-9a-f]*'),
  destination_sha256 TEXT NOT NULL CHECK (length(destination_sha256) = 64 AND destination_sha256 NOT GLOB '*[^0-9a-f]*'),
  workflow_sha TEXT NOT NULL CHECK (length(workflow_sha) = 40 AND workflow_sha NOT GLOB '*[^0-9a-f]*'),
  query_sha256 TEXT NOT NULL CHECK (length(query_sha256) = 64 AND query_sha256 NOT GLOB '*[^0-9a-f]*'),
  dispatch_state TEXT NOT NULL CHECK (dispatch_state IN ('unknown', 'run_known')),
  upstream_run_id INTEGER,
  created_at INTEGER NOT NULL CHECK (typeof(created_at) = 'integer' AND created_at > 0),
  expires_at INTEGER NOT NULL CHECK (typeof(expires_at) = 'integer' AND expires_at > created_at AND expires_at - created_at <= 1800),
  CHECK ((dispatch_state = 'unknown' AND upstream_run_id IS NULL)
      OR (dispatch_state = 'run_known' AND typeof(upstream_run_id) = 'integer'
          AND upstream_run_id BETWEEN 1 AND 9007199254740991))
);
