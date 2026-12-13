"""Single-request CI test of Common Crawl's published, fixed documentation sample.

Not a research job. No user parameters, retry, files, artifacts or response
content in logs. A transport or validation failure is a failed smoke test.
"""
from archive_record import ArchiveRecordError, decode_response
from live_search import Unavailable, get_raw

# Use the CDXJ record's filename, not the shell example's filename, at https://www.commoncrawl.org/cdxj-index.
SAMPLE_URL = (
    "https://data.commoncrawl.org/crawl-data/CC-MAIN-2025-43/"
    "segments/1759648664410.92/warc/CC-MAIN-20251016175923-20251016205923-00549.warc.gz"
)
SAMPLE_RANGE = (160581106, 12695)
SAMPLE_TARGET = "https://commoncrawl.org/get-started"
SAMPLE_TIME = "20251016192109"
SAMPLE_DIGEST = "ZWUFCT57EAYE6Z2QRZ3UF4PQA5TG3BEP"
MEDIA_TYPES = ("application/gzip", "application/x-gzip", "application/octet-stream")


def main():
    try:
        compressed, _, _, _ = get_raw(
            SAMPLE_URL,
            {"Accept": ", ".join(MEDIA_TYPES), "Accept-Encoding": "identity",
             "User-Agent": "AIWritingOffice/1.0 (one published documentation fixture)"},
            limit=SAMPLE_RANGE[1], media_types=MEDIA_TYPES, archive_range=SAMPLE_RANGE,
        )
    except Unavailable as exc:
        raise SystemExit(f"Common Crawl fixed-sample range unavailable: {exc.code}") from None
    except (OSError, ValueError):
        raise SystemExit("Common Crawl fixed-sample transport failed") from None
    try:
        record = decode_response(compressed, target=SAMPLE_TARGET, timestamp=SAMPLE_TIME, cdx_digest=SAMPLE_DIGEST)
    except ArchiveRecordError as exc:
        raise SystemExit(f"Common Crawl fixed-sample record rejected: {exc}") from None
    if record.media_type != "text/html":
        raise SystemExit("Common Crawl fixed sample changed media type")
    print(f"HTTP 206; one record; {len(compressed)} compressed bytes; "
          f"{len(record.body)} payload bytes; exact URL/time/digest verified; storage=none; ai_calls=0")


if __name__ == "__main__":
    main()
