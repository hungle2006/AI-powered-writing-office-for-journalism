"""Fixed public sources for the reviewed corpus; never use a caller-supplied URL."""
import json
import math
import re
import time
from urllib.parse import urlsplit

from .engine import now_iso, sha
from .extract import extract
from .fetch import UA

SAMPLE = "https://example.org/"
YEAR = "2024"
WDI_ROOT = "https://api.worldbank.org/v2/country/VNM/indicator/"
SERIES = {
    "SP.POP.TOTL": ("Dân số Việt Nam", "Population, total", "người", 1_000_000_000),
    "SP.DYN.LE00.IN": ("Tuổi thọ Việt Nam", "Life expectancy at birth, total (years)", "năm", 150),
}
ADDITIONAL_SERIES = {
    "NY.GDP.PCAP.CD": ("GDP bình quân đầu người Việt Nam", "GDP per capita (current US$)", "USD hiện hành", 1_000_000),
    "NY.GDP.MKTP.KD.ZG": ("Tăng trưởng GDP Việt Nam", "GDP growth (annual %)", "%", 100),
    "EG.ELC.ACCS.ZS": ("Tiếp cận điện Việt Nam", "Access to electricity (% of population)", "% dân số", 100),
    "IT.NET.USER.ZS": ("Sử dụng Internet Việt Nam", "Individuals using the Internet (% of population)", "% dân số", 100),
}
API_URLS = {WDI_ROOT + k + "?date=" + YEAR + "&format=json": k for k in SERIES}
EXPANDED_API_URLS = {WDI_ROOT + k + "?date=" + YEAR + "&format=json": k for k in ADDITIONAL_SERIES}
ALL_API_URLS = {**API_URLS, **EXPANDED_API_URLS}
VGP = "https://en.baochinhphu.vn/viet-nams-population-ranks-third-in-southeast-asia-111250107151701807.htm"
SCHEMA_V2 = "office.native-search-batch.v2"
SCHEMA_V3 = "office.native-search-batch.v3"
REVIEWED_URLS = (SAMPLE, *API_URLS)
SCHEMA_V4 = "office.native-search-batch.v4"
REVIEWED_CORPORA = {SCHEMA_V2: REVIEWED_URLS, SCHEMA_V3: (*REVIEWED_URLS, VGP),
                    SCHEMA_V4: (*REVIEWED_URLS, VGP, *EXPANDED_API_URLS)}
VGP_OBSERVATION = re.compile(
    r"(?m)^VGP\s*[-–]\s*As of April 1, 2024, Viet Nam[’']s population reached "
    r"([0-9]{1,3}(?:,[0-9]{3}){2}) people\b[^\n]{0,170}General Statistics Office reported"
)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field")
        result[key] = value
    return result


def indicator_source(url, raw, fetched_at):
    key = ALL_API_URLS[url]
    vi, en, unit, ceiling = (SERIES | ADDITIONAL_SERIES)[key]
    floor = -100 if key == "NY.GDP.MKTP.KD.ZG" else 0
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
            type(value) in (int, float) and floor <= value <= ceiling and math.isfinite(value)
            and (key not in SERIES or value > 0) and
            (key != "SP.POP.TOTL" or type(value) is int)):
        raise ValueError("Unexpected World Development Indicators observation")
    title = f"{vi} {YEAR} | World Bank WDI {key}"
    body = (f"{vi} ({en}), {YEAR}: {value} {unit}.\n"
            f"Nguồn: World Bank, World Development Indicators, Viet Nam (VNM), {key}; CC BY 4.0.\n"
            "Bản trình bày tiếng Việt từ dữ liệu API; không phải trích dẫn nguyên văn. "
            "Các chỉ số cùng bộ dữ liệu không phải là hai nguồn xác nhận độc lập.")
    return snapshot(url, title, body, raw, fetched_at)


def snapshot(url, title, body, raw, fetched_at):
    raw_sha, body_sha = sha(raw), sha(body.encode())
    sid = sha((url + "\n" + raw_sha + "\n" + body_sha + "\n" + title).encode())
    return dict(id=sid, url=url, title=title, body=body, body_sha256=body_sha,
                raw_sha256=raw_sha, fetched_at=fetched_at)


def reviewed_payload(engine, url, transport, cache, *, media_types):
    # Same pinned transport, robots policy and persistent host spacing as the crawler.
    host = urlsplit(url).hostname
    robot = engine._robots(url, transport, time.sleep, time.time, cache, discover_sitemaps=False)
    rate = robot.request_rate(UA)
    delay = max(1, robot.crawl_delay(UA) or 1, rate.seconds / rate.requests if rate and rate.requests else 0)
    if delay > 60 or not robot.can_fetch(UA, url):
        raise ValueError("Reviewed source denied by robots.txt")
    engine._pace(host, delay, time.sleep, time.time)
    status, media, raw, directive, charset = transport(url)
    if status != 200 or media not in media_types or set(re.findall(r"[a-z]+", directive.lower())) & {"noindex", "none"}:
        raise ValueError(f"Reviewed data unavailable or not indexable (HTTP {status})")
    return media, raw, charset


def collect_indicators(engine, transport, *, expanded=False):
    cache = {}
    for url in (EXPANDED_API_URLS if expanded else API_URLS):
        _, raw, _ = reviewed_payload(engine, url, transport, cache, media_types={"application/json"})
        yield indicator_source(url, raw, now_iso())


def vgp_source(raw, fetched_at, charset=None):
    """Extract one dated public statistic, not the copyrighted article."""
    if len(raw)>200_000:
        raise ValueError("Oversized VGP article")
    title, content, _, noindex = extract(VGP, "text/html", raw, charset)
    values = VGP_OBSERVATION.findall(content)
    if noindex or "ranks third in Southeast Asia" not in title or len(values)!=1:
        raise ValueError("Unexpected or non-indexable VGP article")
    count = int(values[0].replace(",", ""))
    if not 1 <= count <= 1_000_000_000:
        raise ValueError("Unexpected VGP population observation")
    body = (f"Dân số Việt Nam tại ngày 1/4/2024: {count} người.\n"
            "Nguồn: Cổng Thông tin điện tử Chính phủ (VGP), dẫn Tổng cục Thống kê (GSO) "
            "về Điều tra dân số và nhà ở giữa kỳ 2024.\n"
            "Số liệu tại thời điểm điều tra; không đánh đồng với ước tính dân số năm trong World Bank WDI. "
            "Diễn đạt lại dữ kiện, không phải trích dẫn nguyên văn.")
    return snapshot(VGP, "Điều tra giữa kỳ: dân số Việt Nam ngày 1/4/2024 | VGP", body, raw, fetched_at)


def collect_vgp(engine, transport):
    _, raw, charset = reviewed_payload(engine, VGP, transport, {}, media_types={"text/html"})
    return vgp_source(raw, now_iso(), charset)
