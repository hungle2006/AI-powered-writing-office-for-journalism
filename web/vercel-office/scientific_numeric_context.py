"""Explicit local cohort/sample cues. Missing or ambiguous cues establish nothing."""
import re

POPULATIONS = {
    "adults": ("adults", "adult participants", "người trưởng thành"),
    "children": ("children", "child participants", "trẻ em"),
    "women": ("women", "female participants", "phụ nữ"),
    "men": ("men", "male participants", "nam giới"),
    "students": ("students",),
    "school_students": ("school students", "học sinh"),
    "university_students": ("university students", "sinh viên"),
    "patients": ("patients", "bệnh nhân"),
}
POPULATION_BY_FORM = {form: name for name, forms in POPULATIONS.items() for form in forms}
POPULATION = re.compile(
    r"(?<!\w)(?:population|study population|đối tượng|quần thể)[ \t]*[:=][ \t]*("
    + "|".join(re.escape(form).replace(r"\ ", r"[ \t]+")
               for form in sorted(POPULATION_BY_FORM, key=len, reverse=True))
    + r")(?=[ \t]*(?:[,;.!?\n\r]|$))", re.I,
)
SAMPLE_SIZE = re.compile(
    r"(?<![\w-])(?:n|sample[ \t]+size|cỡ[ \t]+mẫu)[ \t]*[:=][ \t]*"
    r"([1-9][0-9]{0,8})(?![\w]|[.,/]\d)", re.I,
)
HORIZONTAL_SPACE = re.compile(r"[ \t]*")
DENOMINATOR = re.compile(
    r"(?<![\w-])(?:denominator|mẫu[ \t]+số)[ \t]*[:=][ \t]*"
    r"([1-9][0-9]{0,8})(?![\w]|[.,/]\d)", re.I,
)


# A range, fraction, uncertainty, or formatted number does not establish an
# exact integer cue. Test the real suffix even beyond the local cue window;
# e.g. we must never infer sample size 1 from "1 000". Do not normalize it.
_GAP = r"[ \t\u00a0\u2009\u202f]"
_COUNT_CONTINUATION = re.compile(
    rf"(?:(?:{_GAP}*(?:[-−‐‑–—±/⁄∕]|\+/-){_GAP}*|{_GAP}+(?:to|through|đến|tới){_GAP}+)"
    rf"[+−-]?(?:[0-9]|\.[0-9])|{_GAP}+[0-9]|['’][0-9]|{_GAP}*[%‰‱])", re.I,
)

def _cue_value(text, match, *, population):
    value = " ".join(match[1].casefold().split())
    if population:
        # re.I uses simple case matching (dotless ı matches i), but casefold()
        # keeps such a spelling distinct: it is not an allowlisted label.
        return POPULATION_BY_FORM.get(value)
    if not _COUNT_CONTINUATION.match(text, match.end()):
        return value
    return None


def _unique_cue(pattern, text, left, right, lo, hi, *, population=False):
    values = set()
    # Search locally but keep the real lookahead at the window edge. Integer
    # cues may be followed by a 2-character ratio/decimal suffix. Population
    # labels can be followed by arbitrary horizontal space and then a
    # modifier; keep the first real non-space so we do not invent an EOF.
    tail = HORIZONTAL_SPACE.match(text, right).end() + 1 if population else right + 2
    for match in pattern.finditer(text, left, min(len(text), tail)):
        if match.start() >= right:
            break
        if match.end() > right:
            continue
        start, end = match.span(1)
        if start < hi and lo < end:
            continue
        value = _cue_value(text, match, population=population)
        if value is not None:
            values.add(value)
    return next(iter(values)) if len(values) == 1 else None


def explicit_context(text, left, right, lo, hi):
    """One unique labelled cue in the existing local clause window only.

    No inference from titles, a different clause, implicit population prose,
    ratios, formatted denominators, or omitted conditions is permitted.
    """
    return (_unique_cue(POPULATION, text, left, right, lo, hi, population=True),
            _unique_cue(SAMPLE_SIZE, text, left, right, lo, hi),
            _unique_cue(DENOMINATOR, text, left, right, lo, hi))


def context_mismatches(context, source_context):
    names = ("different_explicit_population", "different_explicit_sample_size",
             "different_explicit_denominator")
    return [name for name, left, right in zip(names, context, source_context)
            if left is not None and right is not None and left != right]


def context_data(context):
    return {key: value for key, value in zip(
        ("explicit_population", "nearby_sample_size", "nearby_denominator"), context)
            if value is not None}


def witness_bounds(text, lo, hi, context):
    """Include the literal labels behind new comparison fields in the witness."""
    start, end = max(0, lo - 50), min(len(text), hi + 50)
    for pattern, expected, population in zip(
            (POPULATION, SAMPLE_SIZE, DENOMINATOR), context, (True, False, False)):
        if expected is None:
            continue
        for match in pattern.finditer(text, max(0, lo - 80)):
            if match.start() > hi + 80:
                break
            value = _cue_value(text, match, population=population)
            if value == expected and match.end() <= hi + 80:
                start, end = min(start, match.start()), max(end, match.end())
    return start, end
