"""Bounded claim-to-excerpt attribution; never grants semantic or factual certainty."""
import hashlib
import json
import re

SCHEMA = "office.claim-attribution.v1"
MAX_CLAIMS = 120
MAX_REPORT_BYTES = 24000
CAUSAL = re.compile(r"\b(?:caus(?:e[sd]?|ing)|leads? to|gây ra|dẫn đến)\b", re.I)
PLAIN_INTEGER = re.compile(r"(0|[1-9][0-9]{0,8})( *%)?")
PROSE = re.compile(r"[^\W\d_]{2,}")
ASSOCIATION = re.compile(r"\b(?:associat\w*|correlat\w*|liên quan|tương quan)\b", re.I)


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _normal(text):
    # Normalize spacing and ordinary terminators, but retain question marks.
    # The same words posed as a question do not attribute an assertion.
    return " ".join(text.strip().rstrip(".;!。 ").split())


def _integer_slot(clause, value_pattern):
    """Keep every other character, including the unit and any qualifiers."""
    value = value_pattern.search(clause)
    if not value or value_pattern.search(clause, value.end()) or not PROSE.search(clause):
        return None
    raw = PLAIN_INTEGER.fullmatch(value[0])
    if not raw:
        return None
    stop = value.start() + len(raw[1])
    return (clause[:value.start()], clause[stop:]), raw[1]


def claim_audit(draft, sources, *, references, trace):
    # Import here to avoid a cycle when the structural audit calls this function.
    from scientific_review import citation_clauses, reference_ids, review_lines, LIST_PREFIX, VALUE, source_text_index

    source_index, conflicts = source_text_index(sources)
    clauses, integers, source_digests = {}, {}, {}
    indexed_sources = set()

    def witness(ident, start, end):
        # Receipts share this immutable source text only within this audit.
        text = source_index[ident]
        if ident not in source_digests:
            source_digests[ident] = _digest(text)
        digest = source_digests[ident]
        receipt = f"{ident}:{digest}:{start}:{end}"
        return {"source_id": ident, "evidence_id": "ev-" + _digest(receipt),
                "source_sha256": digest, "start": start, "end": end,
                "text": text[start:end], "page": None}

    def index_source(ident):
        # Only cited, usable sources can contribute a witness. Keep one
        # transient index per source for the duration of this exact audit.
        if ident in indexed_sources:
            return
        indexed_sources.add(ident)
        text = source_index[ident]
        prefix = LIST_PREFIX.match(text)
        base = prefix.end() if prefix else 0
        for start, clause in citation_clauses(text, references):
            key = _normal(clause)
            if key and len(clause) <= 4000:
                bounds = (base + start, base + start + len(clause))
                clauses.setdefault((ident, key), bounds)
                slot = _integer_slot(key, VALUE)
                if slot:
                    pattern, value = slot
                    variants = integers.setdefault((ident, pattern), {})
                    # Two distinct values suffice to find one contrary example
                    # for any draft literal. Keep first occurrence and order.
                    if len(variants) < 2:
                        variants.setdefault(value, bounds)

    draft_hash, claims, total, report_bytes = _digest(draft), [], 0, 0
    absolute = 0
    line_starts = {}
    for number, line in enumerate(draft.splitlines(keepends=True), 1):
        line_starts[number] = absolute
        absolute += len(line)
    for line_number, line in review_lines(draft, references=references):
        prefix = LIST_PREFIX.match(line)
        base = prefix.end() if prefix else 0
        for offset, clause in citation_clauses(line, references):
            # Keep citation positions as separators, never glue a word or
            # number back together across a label that interrupted it.
            clean = _normal(references.sub(" ", clause))
            if not clean or not re.search(r"\w", clean):
                continue
            total += 1
            if len(claims) == MAX_CLAIMS:
                continue
            start = line_starts[line_number] + base + offset
            end = start + len(clause)
            refs = list(dict.fromkeys(reference_ids(clause, references)))
            usable = [ident for ident in refs if ident in source_index
                      and source_index[ident].strip() and ident not in conflicts]
            exact, excerpts = [], []
            for ident in usable:
                index_source(ident)
                bounds = clauses.get((ident, clean))
                if bounds is not None:
                    exact.append(ident)
                    excerpts.append(witness(ident, *bounds))
            rows = [row for row in trace["items"] if row["line"] == line_number
                    and base + offset <= row["column_start"] < base + offset + len(clause)]
            reasons = []
            if any(ident in conflicts for ident in refs):
                reasons.append("conflicting_source_identity")
            if any(ident not in source_index for ident in refs):
                reasons.append("unknown_source_id")
            if any(ident in source_index and not source_index[ident].strip() for ident in refs):
                reasons.append("source_missing_excerpt")
            if not refs:
                status, reasons = "unsupported", ["no_assigned_evidence"]
            elif reasons or not usable:
                status = "unverifiable"
            elif exact:
                # Even exact source attribution remains subject to source-quality
                # and human review; it is not scientific validation of the claim.
                status = "supported" if len(exact) == len(usable) else "needs_human_review"
                reasons.append("verbatim_clause_in_cited_excerpt")
                if status == "needs_human_review":
                    reasons.append("other_cited_excerpts_not_matched_verbatim")
            else:
                status = "needs_human_review"
                reasons.append("semantic_support_not_established")
            slot = _integer_slot(clean, VALUE)
            alternate = None
            if slot:
                pattern, value = slot
                alternate = next(((ident, bounds) for ident in usable
                                  for other, bounds in integers.get((ident, pattern), {}).items()
                                  if other != value), None)
                if alternate:
                    reasons.append("same_wording_different_integer")
                    if status == "supported":
                        status = "needs_human_review"
            if any(row["status"] == "numeric_context_requires_review" for row in rows):
                # Report the mismatch without obscuring an unresolved source.
                if status == "supported":
                    status = "needs_human_review"
                reasons.append("explicit_numeric_context_mismatch")
            if (CAUSAL.search(clean) and any(ASSOCIATION.search(source_index[ident]) for ident in usable)
                    and len(exact) != len(usable)):
                reasons.append("causal_inference_requires_review")
            for row in rows:
                for match in row["matches"]:
                    ident = match["source_id"]
                    if ident in usable and len(excerpts) < 4 and not any(hit["source_id"] == ident for hit in excerpts):
                        excerpts.append(witness(ident, match["start"], match["end"]))
            if alternate:
                alt_id, (lo, hi) = alternate
                if not any((w["source_id"], w["start"], w["end"]) == (alt_id, lo, hi) for w in excerpts):
                    excerpts.append(witness(alt_id, lo, hi))
            ident = "claim-" + _digest(f"{draft_hash}:{start}:{end}")
            claim = {"claim_id": ident, "claim_text": draft[start:end], "line": line_number,
                           "start": start, "end": end,
                           "claim_type": "numerical" if VALUE.search(clean) else "textual",
                           "source_ids": refs, "evidence_ids": [x["evidence_id"] for x in excerpts],
                           "exact_excerpts": excerpts, "page_references": [],
                           "verification_status": status, "reasons": reasons,
                           "review_status": "pending_human_review"}
            size = len(json.dumps(claim, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
            # Keep the existing 64 KB durable result envelope usable. Omit whole
            # report entries, never slice a claim or an exact source excerpt.
            if report_bytes + size <= MAX_REPORT_BYTES:
                claims.append(claim)
                report_bytes += size
    return {"schema": SCHEMA, "draft_sha256": draft_hash, "claims": claims,
            "claim_count": total, "truncated": total > len(claims),
            "omitted_claims": total - len(claims), "report_budget_utf8_bytes": MAX_REPORT_BYTES,
            "numeric_trace_truncated": trace["truncated"],
            "verification_scope": "verbatim_source_attribution_and_explicit_numeric_cues_only",
            "limitation": "Clause segmentation is heuristic. Supported means verbatim attribution in every cited saved "
                          "source, not factual or scientific truth. Paraphrases, contradictions, population equivalence and methods "
                          "need human or separately authorized semantic review. Page locations are unavailable in text-only sources."}
