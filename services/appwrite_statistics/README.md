# Appwrite Statistics pilot

Private, deterministic descriptive statistics function. Runtime: Python 3.12;
entry point `main.py`; no third-party runtime dependencies. No AI, network calls,
storage, or logging of input. No changes to the default local statistical engine.

Deployment contract: free project, execute permissions empty (server-side key
only), no schedule, no function scopes, no public domain. Upload only `main.py`
and `requirements.txt`. Use a dedicated execution-only credential held in a
server secret store; never expose it to the browser or add it to Git.

POST `/` with JSON `schema: "office.statistics.worker.v1"`,
`method: "descriptive"`, `values: [2, 4, 6]`, optional boolean
`include_variance`. Returns bounded descriptive results, including sample
standard deviation. Invalid requests get a generic 400, without raw input logs.

The private pilot was deployed and exercised using synthetic values on 2026-12-22.
The Cloud scientific panel includes an optional, owner-only descriptive statistics
comparison. It remains hidden unless the production environment contains
`OFFICE_APPWRITE_STATS_ENDPOINT=https://sgp.cloud.appwrite.io/v1/functions/office-statistics-pilot/executions`
and a sensitive `OFFICE_APPWRITE_STATS_KEY` with only Appwrite's
`executions.write` scope. Review and consent to the exact numeric sample and
destination before execution. Use only non-sensitive samples: the provider
may retain execution records. Results must match the local calculation exactly;
no automatic calls, retries, or replacement of local results. Not connected to Harness.

Offline test: `python3 -m unittest discover -s services/appwrite_statistics`.
