-- One global slot for the official NCBI OAI reader, no retained document data.
CREATE TABLE IF NOT EXISTS office_ncbi_pmc_lease (
  slot INTEGER PRIMARY KEY CHECK(slot = 1),
  owner_id TEXT NOT NULL,
  nonce TEXT NOT NULL,
  available_at INTEGER NOT NULL
);
