-- Isolated, opt-in memory only. No project/document migration.
CREATE TABLE IF NOT EXISTS atlas_memory (
 note_id TEXT PRIMARY KEY,
 owner_id TEXT NOT NULL,
 text TEXT,
 state TEXT NOT NULL CHECK(state IN ('pending','active','deleting','deleted')),
 created_at INTEGER NOT NULL,
 CHECK((state='active' AND text IS NOT NULL) OR (state!='active' AND text IS NULL))
);
CREATE INDEX IF NOT EXISTS atlas_memory_owner_state ON atlas_memory(owner_id,state,created_at);
