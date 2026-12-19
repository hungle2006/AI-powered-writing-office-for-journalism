# Document Worker: offline capacity baseline

Keep the existing PDF/OCR path in Scientific Runtime. The candidate Render
Document Worker has no live endpoint, quota reservation or routing approval.
Do not infer deploy readiness from these measurements.

## Reproduce

With Python 3.12 on Linux and `web/vercel-office/requirements.txt` installed:

```sh
python scripts/measure_document_worker.py --repeats 3
```

The probe invokes the existing text and Vietnamese OCR tests, with their
synthetic fixtures, through Scientific Runtime. The OCR case tests a four-page
batch and continuation; it also includes the associated validation checks.
There is no model, uploaded user file, provider request, persistence, or
machine-wide benchmark. A failed fixture exits without a success receipt.

Measured on Linux x86-64, Python 3.12.16, pinned to one logical CPU:

| Fixture, three fresh runs each | Median elapsed | Highest fixture-process RSS |
| --- | ---: | ---: |
| Embedded PDF text | 0.3185 s | 25,976 KiB |
| Vietnamese OCR batch and continuation | 2.3231 s | 163,000 KiB |

RSS is the highest observed resident footprint of a single fixture process,
not combined parent/worker RSS, memory allocated by a whole deployment, or an
OOM guarantee. The measurements do not simulate provider CPU throttling,
cold start, upload, concurrency or pressure from other requests. They do not
cover English OCR or table reconstruction.

## Launch boundary

[Render lists 512 MB for Free compute](https://render.com/pricing).
[Free web services](https://render.com/docs/free) cannot receive private-network
traffic, spin down when idle and share a workspace's free instance hours.
Keep the document route off until there is an approved endpoint boundary and
verified headroom that does not consume the existing search pilot's capacity.

Before commissioning: measure whole-service peak memory and bounded CPU, verify
one job at a time, authenticated exact input, ephemeral cleanup, and the
workspace's actual spending/quota controls. Do not send real documents to an
unverified provider. Retain the current deterministic fallback.

## Text-only execution artifact (not a hosting service)

The separate offline image packages the existing parser as a non-root,
single-use stdin job. It has no port, accepts no paths or URLs, and cannot
select OCR or extra Python roots. CI runs it read-only with networking
disabled, one CPU and a 512 MiB container limit. That checks the test
container, not a provider. Never deploy this as a Render web service or
treat it as authorization to move documents. OCR and any authenticated
provider transport remain separate.
