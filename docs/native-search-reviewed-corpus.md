# Reviewed Native Search corpus (free pilot)

The GitHub job collects three fixed records: the legacy Example.org smoke-test
page, and two Vietnam 2024 observations (population and life expectancy at
birth) from World Bank WDI (CC BY 4.0). Vietnamese descriptions are translations
and formatted API data, not verbatim quotations. Both observations share one
publisher and are not independent corroboration. Search does not fetch new
pages on demand or search the whole web.

Before activation, run the GitHub Actions batch on the reviewed commit. Check
the run, artifact integrity, and exact source URLs/data. A missing or denied
source fails the job; do not activate partial or manually substituted data.

Apply the additive statements from backend/native-search/schema.sql to the
dedicated Search D1 (not the account/project database). Generate prepared
statements by running python backend/native-search/prepare_batch.py --corpus
against the downloaded native-search-batch.json. Run the prepared statements
in order as one D1 binding batch where available. The last statement publishes
only the complete exact set of indexed IDs. Verify the D1 active slot before
enabling SEARCH_CORPUS_VERSION=2 on the existing Worker, with its original
SEARCH_DB and OFFICE_SEARCH_TOKEN bindings. Do not configure an ingest route
or give GitHub any production secrets.

Only current IDs are searched; known historical IDs stay readable for saved
evidence. The original one-page tables remain untouched. For functional
rollback, remove SEARCH_CORPUS_VERSION and verify the legacy retrieval; for
a data-only rollback restore the previously recorded exact active ID set.
Do not recreate or clear D1 during a rollback. No scheduled ingestion
or historical purge is enabled by this change.

Acceptance: signed-in Product finds both World Bank observations with public
queries, including accented/unaccented forms, and the legacy sample remains
readable. Search itself calls no models and never auto-approves a citation.
