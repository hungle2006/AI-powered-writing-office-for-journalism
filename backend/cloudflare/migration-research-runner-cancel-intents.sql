-- A one-shot cancel fence, not a queue or proof of cancellation. The live
-- checkpoint supplies authorization, scope, run identity and expiry.
CREATE TABLE IF NOT EXISTS research_runner_cancel_intents (
  owner_id TEXT PRIMARY KEY NOT NULL REFERENCES research_runner_checkpoints(owner_id) ON DELETE CASCADE,
  attempt_id TEXT NOT NULL CHECK (length(attempt_id) = 64 AND attempt_id NOT GLOB '*[^0-9a-f]*')
);
