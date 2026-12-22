"""Editorial checks only: a valid citation label is not support for a claim."""
from datetime import date
import re

from scientific_numeric_context import explicit_context
from scientific_quality import ISSUE_ROUTES, quality_report
from scientific_review_citations import (
    LIST_PREFIX, SOURCE_REF, VALUE, citation_audit, citation_clauses,
    reference_ids, review_lines, review_reference_pattern, source_reference_checks,
    source_text_index,
)
from scientific_review_trace import magnitude_key
from scientific_review_trace import numeric_trace as _numeric_trace

# Only explicit, allowlisted forms. In particular, "năm 2024" introduces a
# calendar year and is not a duration unit suffix.
UNIT_FORMS = {
    "years": ("years", "year", "năm"),
    "months": ("months", "month", "tháng"),
    "weeks": ("weeks", "week", "tuần"),
    "days": ("days", "day", "ngày"),
    "people": ("persons", "people", "người"),
    "million_people": ("million people", "million persons", "triệu người"),
    "billion_people": ("billion people", "billion persons", "tỷ người", "tỉ người"),
    "percentage_points": ("percentage points", "percentage point", "điểm phần trăm"),
    "percent": ("percent", "phần trăm"),
    "kg": ("kg",),
    "km": ("km",),
    "m": ("meters", "metres", "meter", "metre"),
    "cm": ("cm",),
    "mg": ("mg",),
    "g": ("grams", "gram"),
    "usd": ("usd",),
    "vnd": ("vnd", "đồng"),
}
UNIT_BY_FORM = {form: unit for unit, forms in UNIT_FORMS.items() for form in forms}
UNIT_SUFFIX = re.compile(
    r"[ \t\u00a0\u2009\u202f]+(" + "|".join(re.escape(form).replace(r"\ ", r"[ \t\u00a0\u2009\u202f]+")
        for form in sorted(UNIT_BY_FORM, key=len, reverse=True)) + r")(?![\w/])(?![ \t]+\d)",
    re.I,
)
EXPLICIT_YEAR = re.compile(r"\b(?:in|for|năm|year[ \t]*:)[ \t\u00a0]+((?:19|20)\d{2})(?![\w./-])", re.I)
# Slash dates require Vietnamese wording; English accepts ISO only.
# Do not guess whether an unqualified 4/1/2024 is d/m/y or m/d/y.
AS_OF_DATE = re.compile(
    r"\b(?:(?:tại[ \t]+(?:thời[ \t]+điểm[ \t]+)?ngày|tính[ \t]+đến[ \t]+ngày)"
    r"[ \t\u00a0]+(?P<vi>[0-9]{1,2}/[0-9]{1,2}/(?:19|20)[0-9]{2})"
    r"|as[ \t]+of[ \t\u00a0]+(?P<iso>(?:19|20)[0-9]{2}-[0-9]{2}-[0-9]{2}))"
    r"(?![\w/-]|\.\d)", re.I,
)
CLAUSE_BREAK = re.compile(r"[;!?？。\r\n]|\.(?!\d)")
STAT_PREFIX = re.compile(
    r"(?<![\w-])(?P<label>"
    r"(?P<adjusted>adjusted[ \t\u00a0\u2009\u202f]+p(?:[- \t]+value)?"
    r"|p(?:[- \t]+value)?[ \t\u00a0\u2009\u202f]+(?:đã[ \t\u00a0\u2009\u202f]+)?hiệu[ \t\u00a0\u2009\u202f]+chỉnh)"
    r"|sample[ \t]+size|cỡ[ \t]+mẫu|p(?:[- \t]+value)?|n)"
    r"[ \t\u00a0\u2009\u202f]*(?P<operator><=|>=|[=<>≤≥])[ \t\u00a0\u2009\u202f]*\Z",
    re.I,
)
STAT_OPERATORS = {"<=": "≤", ">=": "≥"}
def literal(match):
    # Thin and narrow no-break spaces are SI/French unit separators.
    return re.sub(r"[ \u00a0\u2009\u202f]", "", match[0])

def statistical_qualifier(text, lo):
    # Prefixes must be adjacent and explicit; plain values and threshold prose
    # such as "the sample contained 25 people" do not assert a qualifier here.
    match = STAT_PREFIX.search(text, max(0, lo-48), lo)
    if not match:
        return None
    label, operator = match["label"].casefold(), match["operator"]
    kind = ("adjusted_p_value" if match["adjusted"] else
            "p_value" if label.startswith("p") else "sample_size")
    return kind, STAT_OPERATORS.get(operator, operator)


def explicit_as_of_date(text, left, right, lo, hi):
    dates = set()
    for match in AS_OF_DATE.finditer(text, left, right):
        start, end = match.span("vi" if match["vi"] else "iso")
        if start < hi and lo < end:
            continue
        try:
            if match["vi"]:
                day, month, year = map(int, match["vi"].split("/"))
                dates.add(date(year, month, day).isoformat())
            else:
                dates.add(date.fromisoformat(match["iso"]).isoformat())
        except ValueError:
            return None  # Invalid cue must not establish a unique date.
    return next(iter(dates)) if len(dates) == 1 else None


def number_anchors(text):
    """Yield literal value, offsets and narrow lexical qualifiers, not semantic assertions."""
    for match in VALUE.finditer(text):
        if len(match[0]) > 32:
            continue
        value = literal(match)
        lo, hi = match.span()
        suffix = UNIT_SUFFIX.match(text, hi, min(len(text), hi+48))
        unit = "percent" if value.endswith("%") else (
            UNIT_BY_FORM.get(" ".join(suffix[1].casefold().split())) if suffix else None)

        # A nearby explicit year is associated only inside the same short clause,
        # and only when it is the sole distinct anchored year in the window.
        left = max(0, lo-80)
        for boundary in CLAUSE_BREAK.finditer(text, left, lo):
            left = boundary.end()
        # Search from the number end; preserve decimal periods within the number.
        right = min(len(text), hi+80)
        boundary = CLAUSE_BREAK.search(text, hi, right)
        if boundary:
            right = boundary.start()
        years = {year[1] for year in EXPLICIT_YEAR.finditer(text, left, right)
                 if year.span(1) != (lo, hi)}
        year = next(iter(years)) if len(years) == 1 else None
        as_of = explicit_as_of_date(text, left, right, lo, hi)
        yield value, (lo, hi, unit, year, statistical_qualifier(text, lo), as_of,
                      explicit_context(text, left, right, lo, hi))


def numeric_trace(draft, sources, *, references=SOURCE_REF):
    """Locate numeric tokens in cited excerpts and flag explicit context mismatches."""
    return _numeric_trace(draft, sources, references=references,
                          number_anchors=number_anchors, citation_clauses=citation_clauses)


def review_with_claims(draft, sources, *, references=SOURCE_REF):
    """Use real saved excerpts once for structural, numeric and claim attribution."""
    from scientific_claims import claim_audit
    sources = list(sources)
    trace = numeric_trace(draft, sources, references=references)
    audit = citation_audit(draft, sources, references=references)
    audit["claim_audit"] = claim_audit(draft, sources, references=references, trace=trace)
    return audit, trace
