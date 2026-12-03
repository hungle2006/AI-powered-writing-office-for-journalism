-- Additive migration. Apply only to an approved isolated D1 environment.
CREATE TABLE IF NOT EXISTS hybrid_devices(
 id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 label TEXT NOT NULL CHECK(length(label) BETWEEN 1 AND 60),
 state TEXT NOT NULL CHECK(state IN('pending','active','revoked')),
 code_hash TEXT UNIQUE, code_expires INTEGER, token_hash TEXT UNIQUE, token_expires INTEGER,
 created_at INTEGER NOT NULL, last_seen INTEGER, activity TEXT NOT NULL DEFAULT 'idle'
 CHECK(activity IN('idle','busy','paused'))
);
CREATE INDEX IF NOT EXISTS hybrid_device_owner ON hybrid_devices(owner_id,created_at);
