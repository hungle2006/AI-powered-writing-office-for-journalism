"""Normalize fixed-registry discovery without following document-supplied links.

Europe PMC's lite response is bibliographic metadata. DOI-less records are
omitted to preserve the existing DOI-addressed citation/handoff contract.
Nothing here downloads abstracts, PDFs, publisher pages, or a pagination URL.
"""
import re
from urllib.parse import urlencode


EUROPEPMC_ENDPOINT = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def europepmc_path(query, limit):
    if (not isinstance(query, str) or not 1 <= len(query.strip()) <= 180
            or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in query)
            or type(limit) is not int or not 1 <= limit <= 10):
        raise ValueError("Europe PMC requires a bounded public query and 1–10 results")
    return "?" + urlencode({"query": query.strip(), "format": "json",
                             "resultType": "lite", "pageSize": limit})


def europepmc_rows(message, limit):
    """Validate the bounded page before either discovery surface maps records."""
    if (not isinstance(message, dict) or "error" in message or "errMsg" in message
            or type(message.get("hitCount")) is not int or message["hitCount"] < 0
            or not isinstance(message.get("resultList"), dict)
            or not isinstance(message["resultList"].get("result"), list)):
        raise ValueError("Invalid Europe PMC search response")
    rows = message["resultList"]["result"]
    if len(rows) > limit or (message["hitCount"] == 0 and rows):
        raise ValueError("Europe PMC response exceeds the approved result budget")
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("Invalid Europe PMC record")
    return rows


def europepmc_items(message, limit):
    items = []
    for row in europepmc_rows(message, limit):
        year = row.get("pubYear")
        year = int(year) if isinstance(year, str) and re.fullmatch(r"[0-9]{4}", year) else None
        authors = row.get("authorString")
        names = [name.strip() for name in authors.split(",") if name.strip()] if isinstance(authors, str) else []
        items.append({"DOI": row.get("doi"), "title": [row.get("title")],
                      "author": [{"given": name} for name in names[:20]],
                      "published": {"date-parts": [[year]]},
                      "container-title": [row.get("journalTitle")]})
    return items
