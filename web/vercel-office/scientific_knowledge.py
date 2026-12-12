"""Deterministic passage retrieval over one authorized project snapshot.

No network, retained index, model calls, or claims of semantic verification.
All excerpt coordinates refer to the unchanged Python Unicode source string.
"""
import hashlib
import math
import re
import unicodedata
from collections import Counter

POLICY = "office.knowledge-passage-bm25.v1"
MAX_PASSAGE = 500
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
        start = end = None
        for word in _NONSPACE.finditer(text, *block.span()):
            word_start, word_end = word.span()
            if start is not None and word_end - start > MAX_PASSAGE:
                yield start, end, text[start:end]
                start = end = None
            # Skip indivisible oversized tokens rather than manufacturing a token at a cut.
            if word_end - word_start > MAX_PASSAGE:
                continue
            if start is None:
                start = word_start
            end = word_end
        if start is not None:
            yield start, end, text[start:end]


def _score(tf, length, average):
    norm = 1 - _B + _B * (length / average)
    return tf * (_K1 + 1) / (tf + _K1 * norm)


def retrieve_passages(sources, query):
    """Search only supplied authorized sources, preserving evidence coordinates."""
    terms = tuple(sorted(set(_terms(query))))
    if not terms:
        return None
    candidates = []
    doc_freq = Counter()
    for source_index, (source_id, title, text) in enumerate(sources):
        title_terms = set(_terms(title))
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        for start, end, passage in _passages(text):
            counts = Counter(_terms(passage))
            if not counts:
                continue
            matched = tuple(term for term in terms if term in counts)
            doc_freq.update(matched)
            candidates.append((source_index, source_id, title, title_terms, digest,
                               start, end, passage, counts, matched))
    if not candidates:
        return []
    average = sum(counts.total() for *_, counts, _matched in candidates) / len(candidates)
    weights = {term: math.log1p((len(candidates) - doc_freq[term] + .5) / (doc_freq[term] + .5))
               for term in terms}
    hits = []
    for index, source_id, title, title_terms, digest, start, end, passage, counts, matched in candidates:
        if not matched:
            continue
        length = counts.total()
        score = sum(weights[t] * (_score(counts[t], length, average) + (.25 if t in title_terms else 0))
                    for t in matched)
        evidence = hashlib.sha256(f"{source_id}:{digest}:{start}:{end}".encode("utf-8")).hexdigest()
        hits.append((index, {
            "source_id": source_id, "evidence_id": "ev-" + evidence, "title": title,
            "source_sha256": digest, "start": start, "end": end, "text": passage,
            "matched_terms": len(matched), "relevance": round(score, 8),
        }))
    hits.sort(key=lambda item: (-item[1]["relevance"], item[0], item[1]["start"]))
    return [hit for _, hit in hits[:MAX_HITS]]
