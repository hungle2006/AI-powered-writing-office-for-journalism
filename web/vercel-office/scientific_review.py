"""Editorial checks only: a valid citation label is not support for a claim."""
from datetime import date
import hashlib
from itertools import accumulate
import re
from scientific_numeric_context import explicit_context, context_mismatches, context_data, witness_bounds

REFERENCE_SEPARATOR = re.compile(r"[ \t]*[,;][ \t]*")


def review_reference_pattern(label):
    """Match an entire citation so separators inside it never split a clause."""
    separator = REFERENCE_SEPARATOR.pattern
    return re.compile(rf"\[({label}(?:{separator}{label})*)\]")


SOURCE_REF = review_reference_pattern(r"S\d+")


def reference_ids(text, references):
    for match in references.finditer(text):
        yield from REFERENCE_SEPARATOR.split(match[1])
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
NUMBER = re.compile(r"\d")
# Do not assume dot/comma conventions or convert numeric values between units.
# Leading-dot decimals are literal spellings, not aliases for zero-prefixed
# values. Don't recover them from inside identifiers or other numeric tokens.
# Match a complete e/E exponent before the ordinary decimal alternatives.
# If a malformed exponent fails its suffix check, do not recover its digits
# as a separate scalar (for example, "6.5" from "1e-6.5").
VALUE = re.compile(
    r"(?<!\d[eE][+−-])(?:"
    r"(?<![\w.,/])[+−-]?(?:\d+(?:[.,]\d+)?|\.\d+)[eE][+−-]?\d+"
    r"|(?<![\w.,])[+−-]?\d+(?:[.,/]\d+)*|(?<![\w.,/+−-])[+−-]?\.\d+)"
    r"(?:[ \u00a0\u2009\u202f]*%)?(?![\w]|[.,/]\d)"
)
LIST_PREFIX = re.compile(r"^\s*\d+[.)]\s+")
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
# Require whitespace or end after an ASCII period to keep decimals and DOIs intact.
# This is a conservative local attribution heuristic, not a sentence parser.
CITATION_BREAK = re.compile(r"[;!?？。]+|\.(?=\s|$)")
CITATION_GAP = re.compile(r"\s+")
STAT_PREFIX = re.compile(
    r"(?<![\w-])(?P<label>"
    r"(?P<adjusted>adjusted[ \t\u00a0\u2009\u202f]+p(?:[- \t]+value)?"
    r"|p(?:[- \t]+value)?[ \t\u00a0\u2009\u202f]+(?:đã[ \t\u00a0\u2009\u202f]+)?hiệu[ \t\u00a0\u2009\u202f]+chỉnh)"
    r"|sample[ \t]+size|cỡ[ \t]+mẫu|p(?:[- \t]+value)?|n)"
    r"[ \t\u00a0\u2009\u202f]*(?P<operator><=|>=|[=<>≤≥])[ \t\u00a0\u2009\u202f]*\Z",
    re.I,
)
STAT_OPERATORS = {"<=": "≤", ">=": "≥"}
PERCENT_UNITS = frozenset(("percent", "percentage_points"))



TICK_RUN = re.compile(r"`+")
BACKSLASH_RUN = re.compile(r"\\+")


def _literal_reference_mask(line, references):
    """Blank literal citation labels, keeping every character offset intact."""
    if "`" not in line and "\\[" not in line:
        return line
    # An odd backslash run escapes one following punctuation character.
    escaped = {m.end() for m in BACKSLASH_RUN.finditer(line) if len(m[0]) % 2}
    ticks = list(TICK_RUN.finditer(line))
    closing, by_length = {}, {}
    for i in range(len(ticks) - 1, -1, -1):
        run = ticks[i]
        length = len(run[0])
        opening_length = length - (run.start() in escaped)
        closing[i] = by_length.get(opening_length)
        by_length[length] = i
    spans = []
    i = 0
    while i < len(ticks):
        close = closing[i]
        if close is None:
            i += 1
        else:
            spans.append((ticks[i].end(), ticks[close].start()))
            i = close + 1
    parts, cursor, span = [], 0, 0
    for match in references.finditer(line):
        start, end = match.span()
        while span < len(spans) and spans[span][1] <= start:
            span += 1
        if start in escaped or (span < len(spans) and spans[span][0] <= start < spans[span][1]):
            parts.extend((line[cursor:start], " " * (end - start)))
            cursor = end
    return "".join((*parts, line[cursor:])) if parts else line


# Cross-line inline spans are supported within ordinary prose only. Existing
# lines with block syntax keep the previous single-line treatment.
BLOCK_BOUNDARY = re.compile(
    r"^(?: {4}| {0,3}\t| {0,3}(?:[>|<]|"
    r"[-+*](?:[ \t]|$)|[0-9]{1,9}[.)](?:[ \t]|$)|"
    r"(?:-[ \t]*){3,}$|(?:\*[ \t]*){3,}$|(?:_[ \t]*){3,}$|"
    r"(?:=+|-+)[ \t]*$|\[[^\]\n]+\]:))"
)


def _review_paragraph(lines, references, bibliography):
    if len(lines) == 1:
        number, line = lines[0]
        yield number, _literal_reference_mask(line, references), bibliography
    elif lines:
        # Only labels are replaced, with same-length spaces; split back into
        # the original physical lines so offsets, attribution and receipts stay
        # anchored to the manuscript instead of to normalized Markdown.
        block = _literal_reference_mask("\n".join(line for _, line in lines), references)
        for (number, _), masked in zip(lines, block.split("\n"), strict=True):
            yield number, masked, bibliography


ATX_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*)|$)")
CLOSING_HEADING = re.compile(r"[ \t]+#+[ \t]*$")
SETEXT_UNDERLINE = re.compile(r"^ {0,3}([=-])\1*[ \t]*$")
BIBLIOGRAPHY_TITLES = frozenset({
    "references", "bibliography", "tài liệu tham khảo", "danh mục tài liệu tham khảo",
    "tài liệu nguồn",  # Iris's existing generated section heading.
})


def _scoped_review_lines(draft, references):
    fence = bibliography_level = None
    paragraph = []
    for line_number, line in enumerate(draft.splitlines(), 1):
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
            continue
        heading = ATX_HEADING.match(line)
        prose = bool(line.strip()) and not (heading or re.match(r"^\s*#{1,6}\s", line))
        bibliography = bibliography_level is not None
        if marker or not prose or BLOCK_BOUNDARY.match(line):
            # A setext underline makes its whole paragraph a heading. Keep
            # yielding that text as before; only the section scope changes.
            setext = SETEXT_UNDERLINE.match(line) if paragraph and not marker else None
            setext_title = " ".join(text for _, text in paragraph) if setext else ""
            yield from _review_paragraph(paragraph, references, bibliography)
            paragraph.clear()
            if marker:
                fence = marker[1]
            elif heading or setext:
                level = len(heading[1]) if heading else 1 if setext[1] == "=" else 2
                content = CLOSING_HEADING.sub("", heading[2] or "") if heading else setext_title
                title = " ".join(content.split()).rstrip(":：").rstrip().casefold()
                if bibliography and level <= bibliography_level:
                    bibliography_level = None
                if bibliography_level is None and title in BIBLIOGRAPHY_TITLES:
                    bibliography_level = level
            elif prose:
                yield line_number, _literal_reference_mask(line, references), bibliography
        else:
            paragraph.append((line_number, line))
    yield from _review_paragraph(paragraph, references, bibliography_level is not None)


def review_lines(draft, *, references=SOURCE_REF):
    """Yield only potential claim text, with original physical lines and offsets."""
    for line_number, line, bibliography in _scoped_review_lines(draft, references):
        if not bibliography:
            yield line_number, line


def source_reference_checks(draft, known_ids, *, references=SOURCE_REF):
    """A bibliography can contain unknown labels but cannot support body claims."""
    known = set(known_ids)
    unknown, present = set(), False
    for _, line, bibliography in _scoped_review_lines(draft, references):
        for ident in reference_ids(line, references):
            if ident not in known:
                unknown.add(ident)
            elif not bibliography:
                present = True
    return {"unknown_source_ids": sorted(unknown), "source_reference_present": present}


def citation_audit(draft, sources, *, references=SOURCE_REF):
    known, conflicts = source_text_index(sources)
    warnings, count = [], 0
    for line_number, line, bibliography in _scoped_review_lines(draft, references):
        refs = set(reference_ids(line, references))
        reasons = []
        if refs - known.keys():
            reasons.append("unknown_source_id")
        if refs & conflicts:
            reasons.append("conflicting_source_identity")
        if not bibliography:
            if any(not known[ref].strip() for ref in (refs & known.keys()) - conflicts):
                reasons.append("source_missing_excerpt")
            if not refs:
                if NUMBER.search(LIST_PREFIX.sub("", line)):
                    reasons.append("numeric_line_without_source_id")
            elif any(not references.search(clause) and VALUE.search(clause)
                     for _, clause in citation_clauses(line, references)):
                reasons.append("numeric_clause_without_source_id")
        if reasons:
            count += 1
            if len(warnings) < 30:
                warnings.append({"line": line_number, "reasons": reasons})
    return {"status": "manual_review_required", "warning_lines": count,
            "warnings": warnings, "truncated": count > len(warnings),
            "limitation": "Warnings grouped by line; numeric citation scope is local to a clause. Citation presence does not verify support."}

def citation_clauses(line, references):
    """Yield local clauses; accept both 'claim [S1].' and 'claim. [S1]'."""
    line = LIST_PREFIX.sub("", line)
    cursor = 0
    matches = iter(references.finditer(line))
    cited = next(matches, None)
    for boundary in CITATION_BREAK.finditer(line):
        if boundary.start() < cursor:
            continue
        while cited and cited.end() <= boundary.start():
            cited = next(matches, None)
        if cited and cited.start() <= boundary.start() < cited.end():
            continue
        end = boundary.end()
        # A citation immediately after sentence-ending punctuation belongs
        # to the preceding text, not to the next prose claim.
        if ";" not in boundary[0]:
            while cited and CITATION_GAP.fullmatch(line, end, cited.start()):
                end = cited.end()
                cited = next(matches, None)
        if line[cursor:end].strip():
            yield cursor, line[cursor:end]
        cursor = end
    if line[cursor:].strip():
        yield cursor, line[cursor:]


def literal(match):
    # Thin and narrow no-break spaces are SI/French unit separators.
    return re.sub(r"[ \u00a0\u2009\u202f]", "", match[0])

def magnitude_key(value):
    # Unit is checked separately. Do not convert % to a fraction, normalize
    # digits/separators, or change the literal saved for display and offsets.
    return value.removesuffix("%")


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


def context_warnings(unit, year, qualifier, as_of, context,
                     source_unit, source_year, source_qualifier, source_as_of, source_context):
    warnings = []
    if unit and source_unit and unit != source_unit:
        warnings.append("different_explicit_unit")
    elif (unit in PERCENT_UNITS and source_unit is None
          or source_unit in PERCENT_UNITS and unit is None):
        warnings.append("missing_explicit_percent_unit")
    if year and source_year and year != source_year:
        warnings.append("different_nearby_explicit_year")
    if as_of and source_as_of and as_of != source_as_of:
        warnings.append("different_explicit_as_of_date")
    if qualifier and source_qualifier:
        if qualifier[0] != source_qualifier[0]:
            warnings.append("different_statistical_quantity")
        elif qualifier[1] != source_qualifier[1]:
            warnings.append("different_statistical_comparator")
    return warnings + context_mismatches(context, source_context)


def qualifier_data(qualifier):
    return {"quantity": qualifier[0], "comparator": qualifier[1]} if qualifier else None


def source_text_index(sources):
    """Separate an ambiguous source ID from identical duplicate excerpts."""
    index, conflicts = {}, set()
    for ident, _, text in sources:
        if ident in index and index[ident] != text:
            conflicts.add(ident)
        index[ident] = text
    return index, conflicts


def numeric_trace(draft, sources, *, references=SOURCE_REF):
    """Locate numeric tokens in cited excerpts and flag explicit context mismatches."""
    texts, conflicts = source_text_index(sources)
    digests = {ident: hashlib.sha256(text.encode("utf-8")).hexdigest()
               for ident, text in texts.items() if ident not in conflicts}
    source_index = {}

    def source_anchors(ident):
        # Only numeric clauses with an unambiguous citation need these anchors.
        if ident not in source_index:
            entries = {}
            for value, anchor in number_anchors(texts[ident]):
                entries.setdefault(magnitude_key(value), []).append(anchor)
            source_index[ident] = entries
        return source_index[ident]

    findings = []
    for line_number, line in review_lines(draft, references=references):
        marker = LIST_PREFIX.match(line)
        base = marker.end() if marker else 0
        for offset, clause in citation_clauses(line, references):
            refs = list(dict.fromkeys(reference_ids(clause, references)))
            cited = [ref for ref in refs if ref in digests and texts[ref].strip()]
            # Replace labels with spaces to avoid gluing neighboring values.
            prose = references.sub(lambda m: " " * len(m[0]), clause)
            distinct = {}
            for value, (lo,hi,unit,year,qualifier,as_of,context) in number_anchors(prose):
                distinct.setdefault((value,unit,year,qualifier,as_of,context), (lo,hi))
            for (value, unit, year, qualifier, as_of, context), (lo,hi) in distinct.items():
                if len(findings) == 24:
                    return trace_report(findings, truncated=True)
                refs_found, all_warnings = [], set()
                for source_id in cited:
                    text, digest = texts[source_id], digests[source_id]
                    anchors = source_anchors(source_id).get(magnitude_key(value))
                    if not anchors:
                        continue
                    chosen, warnings = anchors[0], []
                    # Show a mismatch preferentially, but check all occurrences
                    # so a later matching value never hides disagreement.
                    for anchor in anchors:
                        issues = context_warnings(unit, year, qualifier, as_of, context, *anchor[2:])
                        if issues and not warnings:
                            chosen, warnings = anchor, issues
                        all_warnings.update(issues)
                    source_lo, source_hi, source_unit, source_year, source_qualifier, source_as_of, source_context = chosen
                    start, end = witness_bounds(text, source_lo, source_hi, source_context)
                    match = {"source_id":source_id, "source_sha256":digest,
                             "start":start, "end":end, "text":text[start:end],
                             "value_start":source_lo, "value_end":source_hi}
                    if warnings:
                        match.update(context_warnings=warnings,
                                     explicit_unit=source_unit, nearby_explicit_year=source_year)
                        if "different_explicit_as_of_date" in warnings:
                            match["explicit_as_of_date"] = source_as_of
                        if source_qualifier:
                            match["statistical_qualifier"] = qualifier_data(source_qualifier)
                        match.update(context_data(source_context))
                    refs_found.append(match)
                status = ("numeric_context_requires_review" if all_warnings else "literal_match" if refs_found else
                          "not_found_in_cited_excerpts" if cited else "no_cited_excerpt")
                refs_found.sort(key=lambda match: "context_warnings" not in match)
                item = {"line":line_number, "column_start":base+offset+lo, "column_end":base+offset+hi, "value":value, "status":status, "matches":refs_found[:2]}
                if all_warnings:
                    item.update(context_warnings=sorted(all_warnings), explicit_unit=unit,
                                nearby_explicit_year=year)
                    if "different_explicit_as_of_date" in all_warnings:
                        item["explicit_as_of_date"] = as_of
                    if qualifier:
                        item["statistical_qualifier"] = qualifier_data(qualifier)
                    item.update(context_data(context))
                findings.append(item)
    return trace_report(findings, truncated=False)


def trace_report(findings, *, truncated):
    return {"status":"manual_review_required", "items":findings, "truncated":truncated,
            "limitation":"Literal values and explicit unit/year/as-of-date/statistical and labelled population/sample-size/denominator cues within local clauses only. "
                         "No ratio conversion, semantic support, contradiction, population equivalence or time-period equivalence is established. Missing and ambiguous cues are not compared."}


def review_with_claims(draft, sources, *, references=SOURCE_REF):
    """Use real saved excerpts once for structural, numeric and claim attribution."""
    from scientific_claims import claim_audit
    sources = list(sources)
    trace = numeric_trace(draft, sources, references=references)
    audit = citation_audit(draft, sources, references=references)
    audit["claim_audit"] = claim_audit(draft, sources, references=references, trace=trace)
    return audit, trace

# Stable issue contracts are derived from recorded checks, never from a model's
# self-assessment. Scientific semantics and causal validity remain human work.
ISSUE_ROUTES = {
    'unknown_source_id': ('citation_id', 'oliver', 'FAIL'),
    'conflicting_source_identity': ('metadata_conflict', 'oliver', 'FAIL'),
    'source_missing_excerpt': ('missing_excerpt', 'kai', 'INCOMPLETE'),
    'numeric_line_without_source_id': ('missing_source', 'sofia', 'WARNING'),
    'numeric_clause_without_source_id': ('missing_source', 'sofia', 'WARNING'),
    'no_assigned_evidence': ('unsupported_claim', 'sofia', 'WARNING'),
    'no_cited_excerpt': ('missing_excerpt', 'kai', 'INCOMPLETE'),
    'not_found_in_cited_excerpts': ('numerical_mismatch', 'eva', 'WARNING'),
    'same_wording_different_integer': ('numerical_mismatch', 'eva', 'FAIL'),
    'different_explicit_unit': ('unit_mismatch', 'eva', 'FAIL'),
    'missing_explicit_percent_unit': ('unit_mismatch', 'eva', 'WARNING'),
    'different_nearby_explicit_year': ('time_context_mismatch', 'eva', 'WARNING'),
    'different_explicit_as_of_date': ('time_context_mismatch', 'eva', 'WARNING'),
    'different_explicit_population': ('population_mismatch', 'leo', 'WARNING'),
    'different_explicit_sample_size': ('sample_mismatch', 'leo', 'FAIL'),
    'different_explicit_denominator': ('denominator_mismatch', 'leo', 'FAIL'),
    'different_statistical_quantity': ('statistical_quantity', 'leo', 'FAIL'),
    'different_statistical_comparator': ('statistical_comparator', 'leo', 'FAIL'),
    'causal_inference_requires_review': ('causal_support', 'hugo', 'HUMAN_REVIEW_REQUIRED'),
    'semantic_support_not_established': ('semantic_support', 'noah', 'HUMAN_REVIEW_REQUIRED'),
    'other_cited_excerpts_not_matched_verbatim': ('conclusion_support', 'hugo', 'HUMAN_REVIEW_REQUIRED'),
}

def quality_report(draft, report, *, draft_id, checkpoint_id, checkpoint_sha256, statistics_reconciliation=None):
    from scientific_revision import paragraphs, text_hash
    from harness_contract import digest
    parts = paragraphs(draft); sha = text_hash(draft)
    audit, trace = report.get('citation_audit', {}), report.get('numeric_trace', {})
    claims = audit.get('claim_audit', {})
    require_complete = (isinstance(audit.get('warnings'), list) and isinstance(trace.get('items'), list)
                        and claims.get('schema') == 'office.claim-attribution.v1'
                        and claims.get('draft_sha256') == sha)
    limited = not require_complete or any(x.get('truncated') for x in (audit, trace, claims))
    # Audit receipts number splitlines(); revision spans deliberately preserve
    # the original text and Markdown paragraph boundaries. Join on offsets.
    line_offsets = list(accumulate(map(len, draft.splitlines(keepends=True)), initial=0))
    issues = {}
    def add_issue(line, code, refs=()):
        nonlocal limited
        if type(line) is not int or not 1 <= line < len(line_offsets):
            limited = True; return
        offset = line_offsets[line - 1]
        para = next((p for p in parts if p['start'] <= offset < p['end']), None)
        if para is None:
            limited = True
        category, agent, severity = ISSUE_ROUTES.get(code, ('unclassified_review', 'hugo', 'HUMAN_REVIEW_REQUIRED'))
        key = digest([sha, checkpoint_id, line, code])
        if len(issues) >= 64 and key not in issues:
            limited = True; return
        # One line-level issue may summarize several numeric findings or claims.
        # Keep every available citation up to the receipt budget, not the last one.
        references = set(issues.get(key, {}).get('evidence_references', ()))
        references.update(ref for ref in refs if isinstance(ref, str) and ref)
        if len(references) > 8:
            limited = True
        issues[key] = {'issue_id': 'issue-' + key, 'draft_id': draft_id, 'draft_sha256': sha,
            'source_checkpoint': checkpoint_id, 'source_checkpoint_sha256': checkpoint_sha256,
            'line': line, 'paragraph_id': para['paragraph_id'] if para else None,
            'issue_type': category, 'reason': code, 'severity': severity, 'assigned_agent': agent,
            'evidence_references': sorted(references)[:8], 'verification_status':
            'explicit_lexical_check_only' if severity == 'FAIL' else 'needs_review', 'resolution_status': 'open'}
    for row in audit.get('warnings', [])[:30]:
        for code in row.get('reasons', [])[:16]: add_issue(row.get('line'), code)
    for row in trace.get('items', [])[:24]:
        if row.get('status') != 'literal_match':
            codes = row.get('context_warnings') or [row.get('status', 'unclassified_review')]
            for code in codes[:16]: add_issue(row.get('line'), code, [m.get('source_id') for m in row.get('matches', []) if isinstance(m.get('source_id'), str)])
    for claim in claims.get('claims', [])[:120]:
        if claim.get('verification_status') != 'supported':
            for code in claim.get('reasons', [])[:16]:
                if code != 'verbatim_clause_in_cited_excerpt': add_issue(claim.get('line'), code, claim.get('source_ids', []))
    rows = list(issues.values())
    def gate(number, name, status, scope, unchecked, findings=()):
        ids = [x['issue_id'] for x in findings]
        return {'gate': number, 'name': name, 'status': status, 'checked_scope': scope,
                'not_checked': unchecked, 'issue_ids': ids, 'version': 1, 'human_review_required': bool(unchecked)}
    citations = [x for x in rows if x['assigned_agent'] in ('oliver', 'sofia', 'kai')]
    numbers = [x for x in rows if x['assigned_agent'] in ('eva', 'leo')]
    stats = statistics_reconciliation or {'status': 'NOT_CHECKED', 'scope': 'No direct Statistics checkpoint was checked.'}
    stats_gate = gate(4, 'Statistical Validation', stats['status'], stats['scope'],
                      ['Study design, method assumptions and how the draft uses the results require human review'])
    if 'receipt' in stats:
        stats_gate['calculation_receipt'] = stats['receipt']
    if 'manuscript_p_check' in stats:
        stats_gate['manuscript_p_check'] = stats['manuscript_p_check']
    gates = [
        gate(1, 'Source Integrity', 'INCOMPLETE' if citations or limited else 'HUMAN_REVIEW_REQUIRED',
             'Recorded source IDs and nonempty excerpts only', ['Source credibility, authorship and external metadata beyond recorded checks'], citations),
        gate(2, 'Citation Integrity', 'FAIL' if any(x['severity'] == 'FAIL' for x in citations) else 'INCOMPLETE' if limited else 'WARNING' if citations else 'PASS',
             'Citation labels against the selected saved sources', ['DOI reliability and semantic claim support'], citations),
        gate(3, 'Numerical Consistency', 'FAIL' if any(x['severity'] == 'FAIL' for x in numbers) else 'WARNING' if numbers else 'INCOMPLETE' if limited else 'PASS',
             'Exact literals and explicit nearby unit/date/sample/denominator/comparator cues', ['Implicit units, group equivalence and scientific interpretation'], numbers),
        stats_gate,
        gate(5, 'Claim-Evidence Consistency', 'HUMAN_REVIEW_REQUIRED', 'Verbatim attribution and explicit mismatch heuristics', ['Semantic entailment, causal validity, contradiction and study quality']),
        gate(6, 'Editorial Quality', 'PASS' if draft.strip() else 'FAIL', 'Nonempty text and recorded structural checks', ['Terminology, journal style, tables and specialist editorial review']),
        gate(7, 'Publication Readiness', 'INCOMPLETE' if limited else 'HUMAN_REVIEW_REQUIRED', 'Aggregate current gate coverage', ['Human scientific and publication approval']),
    ]
    return {'schema': 'office.scientific-quality.v1', 'draft_id': draft_id, 'draft_sha256': sha,
            'source_checkpoint': checkpoint_id, 'source_checkpoint_sha256': checkpoint_sha256,
            'gates': gates, 'issues': rows, 'limited': limited, 'publication_approved': False,
            'paragraphs': [{k: p[k] for k in ('paragraph_id', 'start', 'end', 'line', 'sha256')} for p in parts]}
