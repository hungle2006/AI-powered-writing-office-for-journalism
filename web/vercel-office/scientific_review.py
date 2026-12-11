"""Editorial checks only: a valid citation label is not support for a claim."""
import hashlib
import re

SOURCE_REF = re.compile(r"\[(S\d+)\]")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
NUMBER = re.compile(r"\d")
# Literal tokens only. Do not assume dot/comma conventions, units, or comparable time periods.
VALUE = re.compile(r"(?<![\w.,])[+−-]?\d+(?:[.,/]\d+)*(?:[ \u00a0]*%)?(?![\w]|[.,/]\d)")
LIST_PREFIX = re.compile(r"^\s*\d+[.)]\s+")

def review_lines(draft):
    fence = None
    for line_number, line in enumerate(draft.splitlines(), 1):
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
            continue
        if marker:
            fence = marker[1]
            continue
        if line.strip() and not re.match(r"^\s*#{1,6}\s", line):
            yield line_number, line

def citation_audit(draft, sources, *, references=SOURCE_REF):
    known = {ident: bool(text.strip()) for ident, _, text in sources}
    warnings, count = [], 0
    for line_number, line in review_lines(draft):
        refs = set(references.findall(line))
        # Ignore Markdown list numbers and citation labels when looking for a number.
        prose = LIST_PREFIX.sub("", references.sub("", line))
        reasons = []
        if refs - known.keys():
            reasons.append("unknown_source_id")
        if any(ref in known and not known[ref] for ref in refs):
            reasons.append("source_missing_excerpt")
        if not refs and NUMBER.search(prose):
            reasons.append("numeric_line_without_source_id")
        if reasons:
            count += 1
            if len(warnings) < 30:
                warnings.append({"line": line_number, "reasons": reasons})
    return {"status": "manual_review_required", "warning_lines": count,
            "warnings": warnings, "truncated": count > len(warnings),
            "limitation": "Line-based candidate warnings only. Citation presence does not verify support."}

def literal(match):
    return match[0].replace(" ", "").replace("\u00a0", "")

def numeric_trace(draft, sources, *, references=SOURCE_REF):
    """Locate exact numeric tokens in cited excerpts, never certify a claim."""
    source_index = {}
    for ident, _, text in sources:
        entries = {}
        for match in VALUE.finditer(text):
            if len(match[0]) <= 32:
                entries.setdefault(literal(match), match.span())
        source_index[ident] = (text, hashlib.sha256(text.encode("utf-8")).hexdigest(), entries)
    findings = []
    for line_number, line in review_lines(draft):
        refs = list(dict.fromkeys(references.findall(line)))
        cited = [ref for ref in refs if ref in source_index and source_index[ref][0].strip()]
        # Replace labels with spaces to avoid gluing neighboring values.
        prose = LIST_PREFIX.sub("", references.sub(" ", line))
        values = dict.fromkeys(literal(m) for m in VALUE.finditer(prose) if len(m[0]) <= 32)
        for value in values:
            if len(findings) == 24:
                return trace_report(findings, truncated=True)
            refs_found = []
            for source_id in cited:
                text, digest, entries = source_index[source_id]
                if value not in entries:
                    continue
                lo, hi = entries[value]
                start, end = max(0, lo-50), min(len(text), hi+50)
                refs_found.append({"source_id":source_id, "source_sha256":digest,
                                   "start":start, "end":end, "text":text[start:end],
                                   "value_start":lo, "value_end":hi})
                if len(refs_found) == 2:
                    break
            status = ("literal_match" if refs_found else
                      "not_found_in_cited_excerpts" if cited else "no_cited_excerpt")
            findings.append({"line":line_number, "value":value, "status":status, "matches":refs_found})
    return trace_report(findings, truncated=False)

def trace_report(findings, *, truncated):
    return {"status":"manual_review_required", "items":findings, "truncated":truncated,
            "limitation":"Literal numbers only. Matching text does not establish the claim, unit, population, or time period. Missing matches are not contradictions."}
