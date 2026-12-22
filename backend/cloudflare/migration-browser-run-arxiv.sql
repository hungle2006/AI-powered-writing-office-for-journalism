-- One global browser slot, bounded daily budget, no article content or identifiers.
CREATE TABLE IF NOT EXISTS office_browser_run_arxiv_lease (
  slot INTEGER PRIMARY KEY CHECK(slot=1),
  owner_id TEXT NOT NULL,
  nonce TEXT NOT NULL,
  available_at INTEGER NOT NULL,
  utc_day INTEGER NOT NULL,
  calls INTEGER NOT NULL CHECK(calls BETWEEN 1 AND 20)
);
