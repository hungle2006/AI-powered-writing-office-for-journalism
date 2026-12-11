"""Fixed public sources for the reviewed corpus; never use a caller-supplied URL."""
import json
import math
import re
import time
from urllib.parse import urlsplit

from .engine import now_iso, sha
from .fetch import UA

SAMPLE = "https://example.org/"
YEAR = "2024"
WDI_ROOT = "https://api.worldbank.org/v2/country/VNM/indicator/"
SERIES = {
    "SP.POP.TOTL": ("Dân số Việt Nam", "Population, total", "người", 1_000_000_000),
    "SP.DYN.LE00.IN": ("Tuổi thọ Việt Nam", "Life expectancy at birth, total (years)", "năm", 150),
}
API_URLS = {WDI_ROOT + k + "?date=" + YEAR + "&format=json": k for k in SERIES}
REVIEWED_URLS = (SAMPLE, *API_URLS)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field")
        result[key] = value
    return result


def indicator_source(url, raw, fetched_at):
    key = API_URLS[url]
    vi, en, unit, ceiling = SERIES[key]
    if len(raw) > 16_000:
        raise ValueError("Oversized World Development Indicators response")
    document = json.loads(raw, object_pairs_hook=unique_fields)
    if not (isinstance(document, list) and len(document) == 2 and
            isinstance(document[0], dict) and document[0].get("sourceid") in ("2", 2) and
            isinstance(document[1], list) and len(document[1]) == 1 and isinstance(document[1][0], dict)):
        raise ValueError("Unexpected World Development Indicators response")
    item = document[1][0]
    value = item.get("value")
    if not (item.get("indicator") == {"id": key, "value": en} and
            item.get("countryiso3code") == "VNM" and item.get("date") == YEAR and
            type(value) in (int, float) and 0 < value <= ceiling and math.isfinite(value) and
            (key != "SP.POP.TOTL" or type(value) is int)):
        raise ValueError("Unexpected World Development Indicators observation")
    title = f"{vi} {YEAR} | World Bank WDI {key}"
    body = (f"{vi} ({en}), {YEAR}: {value} {unit}.\n"
            f"Nguồn: World Bank, World Development Indicators, Viet Nam (VNM), {key}; CC BY 4.0.\n"
            "Bản trình bày tiếng Việt từ dữ liệu API; không phải trích dẫn nguyên văn. "
            "Các chỉ số cùng bộ dữ liệu không phải là hai nguồn xác nhận độc lập.")
    raw_sha, body_sha = sha(raw), sha(body.encode())
    sid = sha((url + "\n" + raw_sha + "\n" + body_sha + "\n" + title).encode())
    return dict(id=sid, url=url, title=title, body=body, body_sha256=body_sha,
                raw_sha256=raw_sha, fetched_at=fetched_at)


def collect_indicators(engine, transport):
    # Reuse the existing bounded/pinned transport, robots policy and per-host pacing.
    cache = {}
    for url in API_URLS:
        host = urlsplit(url).hostname
        robot = engine._robots(url, transport, time.sleep, time.time, cache)
        rate = robot.request_rate(UA)
        delay = max(1, robot.crawl_delay(UA) or 1, rate.seconds / rate.requests if rate and rate.requests else 0)
        if delay > 60 or not robot.can_fetch(UA, url):
            raise ValueError("Reviewed source denied by robots.txt")
        engine._pace(host, delay, time.sleep, time.time)
        status, media, raw, directive, _ = transport(url)
        if status != 200 or media != "application/json" or set(re.findall(r"[a-z]+", directive.lower())) & {"noindex", "none"}:
            raise ValueError(f"Reviewed data unavailable or not indexable (HTTP {status})")
        yield indicator_source(url, raw, now_iso())
