"""Deterministic passage retrieval over one authorized project snapshot.

No network, retained index, model calls, or claims of semantic verification.
All excerpt coordinates refer to the unchanged Python Unicode source string.
"""
from bisect import bisect_left
import hashlib
from heapq import nsmallest
import math
import re
import unicodedata
from collections import Counter, deque

POLICY = "office.knowledge-passage-bm25.v12"
MAX_PASSAGE = 500
# Query admission is bounded to 180 Unicode characters by scientific_runtime.
# Retain complete words across windows so a searchable phrase is not lost at a seam.
PASSAGE_OVERLAP = 180
MAX_HITS = 10
_BLOCK = re.compile(r"[^\n\r]+")
_NONSPACE = re.compile(r"\S+")
_WORD = re.compile(r"[^\W_]+")
# Keep dash-connected numbers and explicit ± expressions together.
# Keep e/E exponents inside the same literal; do not convert numeric spellings.
# The entire literal retains its original signs, precision and dash spelling.
_EXPONENT = r"(?:\d+(?:[.,]\d+)?|\.\d+)[eE][+−-]?\d+"
_NUMBER = rf"[+−-]?(?:{_EXPONENT}|\d+(?:[.,/]\d+)*|\.\d+)"
_NUMBER_JOIN = r"[ \t\u00a0\u202f]{0,8}[-−‐‑–±][ \t\u00a0\u202f]{0,8}"
_NUMERIC_LITERAL = re.compile(
    rf"(?<![\w.])(?<!\d[,/])(?<![+−-]){_NUMBER}(?:{_NUMBER_JOIN}{_NUMBER})*"
)
_JOIN_AT = re.compile(_NUMBER_JOIN)
_NUMBER_AT = re.compile(_NUMBER)
_NUMERIC_SUFFIX = re.compile(r"[\w]|[.,/]\d")
# Bind an explicitly written rate unit to its own complete numeric literal.
# Point forms take precedence; none of these spellings performs a conversion.
_INLINE_GAP = r"[^\S\r\n]{0,16}"
_UNIT_GAP = r"(?:[^\S\r\n]{1,16}|-)"
_VI_PERCENT = rf"(?:phần|pha\u0302\u0300n){_UNIT_GAP}(?:trăm|tra\u0306m)"
_VI_POINT = r"(?:điểm|đie\u0302\u0309m)"
_RATE_UNIT = re.compile(
    rf"{_INLINE_GAP}(?:(?P<points>percent(?:age)?{_UNIT_GAP}points?|"
    rf"{_VI_POINT}{_UNIT_GAP}{_VI_PERCENT})|(?P<percent>%|percent|{_VI_PERCENT}))(?![\w%\u0300-\u036f])",
    re.IGNORECASE,
)
_K1 = 1.2
_B = 0.75
# Conservative candidate admission, not a calibrated probability of an answer.
# Missing content words must not be hidden by a large BM25 score on common words.
MIN_QUERY_COVERAGE = .85
_STOP_WORDS = frozenset("the a an of in on at for to and or is are was were be by with from what which how please nam la cua tai va ve cho trong voi cac nhung mot co duoc".split())
# Small, inspectable lexical equivalences; these are not semantic embeddings.
# Longest aliases match first and consume complete tokens, never substrings.
_CONCEPTS = {
    "tree_canopy": ("tree canopy", "canopy", "cay xanh", "tan cay"),
    "residential": ("around homes", "khu dan cu", "quanh nha", "residential", "household"),
    "change": ("thay doi", "change"),
    "increase": ("increased", "increase", "tang"),
    "decrease": ("decreased", "decrease", "giam"),
    "sampling": ("lay mau", "chon mau", "co mau", "sampling", "sampled"),
}
_ALIASES = sorted(((tuple(alias.split()), "concept_" + concept)
                   for concept, aliases in _CONCEPTS.items() for alias in aliases),
                  key=lambda pair: (-len(pair[0]), pair[0]))
_ALIASES_BY_FIRST = {}
for _alias, _concept in _ALIASES:
    _ALIASES_BY_FIRST.setdefault(_alias[0], []).append((_alias, _concept))
_ABSENCE = re.compile(
    r"\b(?:no|without|missing|unavailable)\b.{0,100}\b(?:data|measurements?|values?|results?|observations?|figures?)\b|"
    r"\b(?:data|measurements?|measure|values?|results?|observations?|figures?)\b.{0,80}\b(?:not reported|not available|unavailable|missing)\b|"
    r"\b(?:khong|chua)\b.{0,60}\b(?:so do|so lieu|ket qua|du lieu|cong bo|ghi nhan)\b")
_ABSENCE_QUERY = re.compile(r"\b(?:missing|unavailable|not reported|absence|thieu|chua co|khong co|khong cong bo|chua cong bo)\b")
_CLAUSES = re.compile(r"[.!?](?:\s+|$)|;")


def _features(text):
    return _token_features(_terms(text))


def _token_features(tokens):
    features = []
    index = 0
    while index < len(tokens):
        for alias, concept in _ALIASES_BY_FIRST.get(tokens[index], ()):
            if tuple(tokens[index:index + len(alias)]) == alias:
                # A cultural hall is not a residential household.
                if alias == ("quanh", "nha") and tokens[index + 2:index + 4] == ["van", "hoa"]:
                    continue
                features.append(concept)
                if concept in ("concept_increase", "concept_decrease"):
                    features.append("concept_change")
                index += len(alias)
                break
        else:
            if tokens[index] not in _STOP_WORDS:
                features.append(tokens[index])
            index += 1
    return features


def _missing_measurement(passage, query_terms, seeking_absence, normalized):
    if seeking_absence or not _ABSENCE.search(normalized):
        return False
    clauses = [" ".join(_terms(clause)) for clause in _CLAUSES.split(passage) if clause.strip()]
    absent = [clause for clause in clauses if _ABSENCE.search(clause)]
    if not absent:
        return False
    # Do not suppress a separate, relevant positive result merely because another
    # sentence disclaims a different measurement. The original source stays intact.
    return not any(not _ABSENCE.search(clause) and
                   len(query_terms.intersection(_features(clause))) / len(query_terms) >= MIN_QUERY_COVERAGE
                   for clause in clauses)


def _terms(text):
    folded = text.casefold()
    # ASCII has no combining marks or characters affected by the đ mapping.
    if folded.isascii():
        return _WORD.findall(folded)
    nfd = unicodedata.normalize("NFD", folded).replace("đ", "d")
    folded = "".join(c for c in nfd if not unicodedata.combining(c))
    return _WORD.findall(folded)


def _passages(text):
    for block in _BLOCK.finditer(text):
        window = deque()
        for word in _NONSPACE.finditer(text, *block.span()):
            word_start, word_end = word.span()
            if word_end - word_start > MAX_PASSAGE:
                if window:
                    start, end = window[0][0], window[-1][1]
                    yield start, end, text[start:end]
                window.clear()
                # An indivisible token is not truncated into manufactured search terms.
                continue
            if window and word_end - window[0][0] > MAX_PASSAGE:
                start, end = window[0][0], window[-1][1]
                yield start, end, text[start:end]
                # Keep a whole-word suffix, including the word crossing the overlap
                # boundary. The second loop guarantees forward progress and the cap.
                overlap_start = end - PASSAGE_OVERLAP
                while len(window) > 1 and window[1][0] <= overlap_start:
                    window.popleft()
                while window and word_end - window[0][0] > MAX_PASSAGE:
                    window.popleft()
            window.append((word_start, word_end))
        if window:
            start, end = window[0][0], window[-1][1]
            yield start, end, text[start:end]


def _literal_spans(text):
    covered_until = 0
    for match in _NUMERIC_LITERAL.finditer(text):
        start, end = match.span()
        # Reject malformed tails instead of backtracking to a shorter number.
        if start < covered_until or _NUMERIC_SUFFIX.match(text, end):
            continue
        # A repeated, matching unit can occur on both sides of a range or
        # uncertainty separator. Keep the literal intact without rewriting either
        # rate spelling or treating different unit categories as equivalent.
        unit = _RATE_UNIT.match(text, end)
        while unit and (separator := _JOIN_AT.match(text, unit.end())):
            following = _NUMBER_AT.match(text, separator.end())
            if not following or _NUMERIC_SUFFIX.match(text, following.end()):
                break
            right_unit = _RATE_UNIT.match(text, following.end())
            if not right_unit or right_unit.lastgroup != unit.lastgroup:
                break
            end, unit = following.end(), right_unit
        covered_until = end
        yield start, end


def _numeric_mentions(text, literals, rates):
    numbers_by_literal, rates_by_literal_and_unit = {}, {}
    for start, end in _literal_spans(text):
        literal = text[start:end]
        if literal not in literals:
            continue
        numbers_by_literal.setdefault(literal, []).append((start, end))
        if rates and (unit := _RATE_UNIT.match(text, end)):
            key = literal, unit.lastgroup
            if key in rates:
                rates_by_literal_and_unit.setdefault(key, []).append((start, unit.end()))
    return numbers_by_literal, rates_by_literal_and_unit


def _contains_mentions(mentions, required, start, end):
    for key in required:
        spans = mentions.get(key, ())
        index = bisect_left(spans, (start,))
        if index == len(spans) or spans[index][1] > end:
            return False
    return True


def _score(tf, length, average):
    norm = 1 - _B + _B * (length / average)
    return tf * (_K1 + 1) / (tf + _K1 * norm)


def retrieve_passages(sources, query):
    """Search only supplied authorized sources, preserving evidence coordinates."""
    query_tokens = _terms(query)
    terms = tuple(sorted(set(_token_features(query_tokens))))
    if not terms:
        return None
    term_set = set(terms)
    numeric_terms = {term for term in terms if term.isdigit()}
    exact_numbers, required_rates = set(), set()
    for start, end in _literal_spans(query):
        literal = query[start:end]
        exact_numbers.add(literal)
        if unit := _RATE_UNIT.match(query, end):
            required_rates.add((literal, unit.lastgroup))
    seeking_absence = bool(_ABSENCE_QUERY.search(" ".join(query_tokens)))
    matches = []
    doc_freq = Counter()
    count = total_length = 0
    for index, (source_id, title, text) in enumerate(sources):
        seen_passages = set()
        title_terms = term_set.intersection(_features(title))
        # Parse before windowing: neither part of a split compound nor
        # the "percent" portion of "percent points" is a complete witness.
        number_mentions, rate_mentions = (
            _numeric_mentions(text, exact_numbers, required_rates) if exact_numbers else ({}, {})
        )
        for start, end, passage in _passages(text):
            raw_tokens = _terms(passage)
            tokens = _token_features(raw_tokens)
            if not tokens:
                continue
            # Nonmatching passages still contribute to BM25 corpus statistics.
            count += 1
            total_length += len(tokens)
            matched = Counter(token for token in tokens if token in term_set)
            if matched:
                doc_freq.update(matched.keys())
            coverage = len(matched) / len(terms)
            if (coverage >= MIN_QUERY_COVERAGE and numeric_terms.issubset(matched)
                    and _contains_mentions(number_mentions, exact_numbers, start, end)
                    and _contains_mentions(rate_mentions, required_rates, start, end)
                    and not _missing_measurement(passage, term_set, seeking_absence, " ".join(raw_tokens))):
                # Identical eligible text in one source has the same BM25
                # score. Keep its earliest valid receipt, not copies that can
                # crowd out other evidence. Corpus statistics and other source
                # identities stay unchanged.
                if passage in seen_passages:
                    continue
                seen_passages.add(passage)
                matches.append((index, source_id, title, title_terms, text, start, end,
                                len(tokens), matched))
    if not matches:
        return []
    average = total_length / count
    weights = {term: math.log1p((count - doc_freq[term] + .5) / (doc_freq[term] + .5))
               for term in terms}

    def rank(match):
        index, _, _, title_terms, _, start, _, length, matched = match
        # Fixed term order retains the original floating-point summation.
        score = sum(weights[t] * (_score(matched[t], length, average) + (.25 if t in title_terms else 0))
                    for t in terms if t in matched)
        return -round(score, 8), index, start

    hashes = {}
    hits = []
    for key, match in nsmallest(MAX_HITS, ((rank(match), match) for match in matches), key=lambda item: item[0]):
        index, source_id, title, _, text, start, end, _, matched = match
        if index not in hashes:
            hashes[index] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        digest = hashes[index]
        evidence = hashlib.sha256(f"{source_id}:{digest}:{start}:{end}".encode("utf-8")).hexdigest()
        hits.append({
            "source_id": source_id, "evidence_id": "ev-" + evidence, "title": title,
            "source_sha256": digest, "start": start, "end": end, "text": text[start:end],
            "matched_terms": len(matched), "query_coverage": round(len(matched) / len(terms), 4),
            "relevance": -key[0],
        })
    return hits
