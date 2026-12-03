# Release gate

- [ ] Full source and binary asset inventory matches production.
- [ ] GitHub build works without fetching the current website.
- [ ] Browser desktop/mobile navigation and 3D rendering tested.
- [ ] Real model call and 429 fallback with explicit authorized credentials.
- [ ] No unapproved provider requests; provider billing safeguards.
- [ ] Read-only local files, accurate CSV metrics, evidence source tracing.
- [ ] Cloud auth, owner isolation, job lease, restart and conflict tests.
- [ ] Windows clean installation and permission revoke.
- [ ] Human approval before final publication; rollback verified.

Router unit tests use only fake adapters; they do not establish live API connectivity.
