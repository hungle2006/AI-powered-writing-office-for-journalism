CREATE TABLE IF NOT EXISTS atlas_decisions (
 request_id TEXT PRIMARY KEY,
 day TEXT NOT NULL,
 created_at INTEGER NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('reserved','completed','review'))
);
CREATE INDEX IF NOT EXISTS atlas_decisions_day ON atlas_decisions(day);
