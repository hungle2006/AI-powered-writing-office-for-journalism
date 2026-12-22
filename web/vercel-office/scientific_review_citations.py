"""Literal citation syntax, draft scope, and saved source identity checks."""
import re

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
# Require whitespace or end after an ASCII period to keep decimals and DOIs intact.
# This is a conservative local attribution heuristic, not a sentence parser.
CITATION_BREAK = re.compile(r"[;!?？。]+|\.(?=\s|$)")
CITATION_GAP = re.compile(r"\s+")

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


def source_text_index(sources):
    """Separate an ambiguous source ID from identical duplicate excerpts."""
    index, conflicts = {}, set()
    for ident, _, text in sources:
        if ident in index and index[ident] != text:
            conflicts.add(ident)
        index[ident] = text
    return index, conflicts
