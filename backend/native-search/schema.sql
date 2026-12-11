CREATE TABLE IF NOT EXISTS native_batch_page (
  slot INTEGER PRIMARY KEY CHECK(slot=1),
  id TEXT NOT NULL,
  url TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  body_sha256 TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,
  fetched_at TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS native_batch_fts
USING fts5(title, body, tokenize='unicode61 remove_diacritics 2');

-- Additive migration. Existing Worker and Example.org receipts remain valid.
CREATE TABLE IF NOT EXISTS native_corpus_snapshot (
  seq INTEGER PRIMARY KEY,
  id TEXT NOT NULL UNIQUE,
  url TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  body_sha256 TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,
  fetched_at TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS native_corpus_fts USING fts5(
  title, body, tokenize='unicode61 remove_diacritics 2'
);
CREATE TABLE IF NOT EXISTS native_corpus_active (
  slot INTEGER PRIMARY KEY CHECK(slot=1),
  ids TEXT NOT NULL CHECK(json_valid(ids) AND json_type(ids)='array')
);
