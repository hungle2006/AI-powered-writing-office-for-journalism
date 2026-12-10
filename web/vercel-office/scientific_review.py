"""Editorial checks only: a valid citation label is not support for a claim."""
import re

SOURCE_REF = re.compile(r"\[(S\d+)\]")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
NUMBER = re.compile(r"\d")

def citation_audit(draft, sources):
    known = {ident: bool(text.strip()) for ident, _, text in sources}
    warnings, count, fence = [], 0, None
    for line_number, line in enumerate(draft.splitlines(), 1):
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
            continue
        if marker:
            fence = marker[1]
            continue
        if not line.strip() or re.match(r"^\s*#{1,6}\s", line):
            continue
        refs = set(SOURCE_REF.findall(line))
        # Ignore Markdown list numbers and citation labels when looking for a number.
        prose = re.sub(r"^\s*\d+[.)]\s+", "", SOURCE_REF.sub("", line))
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
