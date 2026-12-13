"""Deterministic passage retrieval over one authorized project snapshot.

No network, retained index, model calls, or claims of semantic verification.
All excerpt coordinates refer to the unchanged Python Unicode source string.
"""
import hashlib
from heapq import nsmallest
import math
import re
import unicodedata
from collections import Counter, deque

POLICY = "office.knowledge-passage-bm25.v2"
MAX_PASSAGE = 500
# Query admission is bounded to 180 Unicode characters by scientific_runtime.
# Retain complete words across windows so a searchable phrase is not lost at a seam.
PASSAGE_OVERLAP = 180
MAX_HITS = 10
_BLOCK = re.compile(r"[^\n\r]+")
_NONSPACE = re.compile(r"\S+")
_WORD = re.compile(r"[^\W_]+")
_K1 = 1.2
_B = 0.75


def _terms(text):
    nfd = unicodedata.normalize("NFD", text.casefold()).replace("đ", "d")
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


def _score(tf, length, average):
    norm = 1 - _B + _B * (length / average)
    return tf * (_K1 + 1) / (tf + _K1 * norm)


def retrieve_passages(sources, query):
    """Search only supplied authorized sources, preserving evidence coordinates."""
    terms = tuple(sorted(set(_terms(query))))
    if not terms:
        return None
    term_set = set(terms)
    matches = []
    doc_freq = Counter()
    count = total_length = 0
    for index, (source_id, title, text) in enumerate(sources):
        title_terms = term_set.intersection(_terms(title))
        for start, end, passage in _passages(text):
            tokens = _terms(passage)
            if not tokens:
                continue
            # Nonmatching passages still contribute to BM25 corpus statistics.
            count += 1
            total_length += len(tokens)
            matched = Counter(token for token in tokens if token in term_set)
            if matched:
                doc_freq.update(matched.keys())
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
            "matched_terms": len(matched), "relevance": -key[0],
        })
    return hits
