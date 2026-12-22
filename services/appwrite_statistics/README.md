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
It is **not** connected to Harness and is not a live statistics provider for
user data. An explicit preview/consent flow and free-plan verification are
required before any external data transfer; do not silently replace local statistics.

Offline test: `python3 -m unittest discover -s services/appwrite_statistics`.
