"""Numeric witness matching and trace receipts; not a scientific verifier."""
import hashlib

from scientific_numeric_context import context_mismatches, context_data, witness_bounds
from scientific_review_citations import LIST_PREFIX, reference_ids, review_lines, source_text_index

PERCENT_UNITS = frozenset(("percent", "percentage_points"))


def magnitude_key(value):
    # Unit is checked separately. Do not convert % to a fraction, normalize
    # digits/separators, or change the literal saved for display and offsets.
    return value.removesuffix("%")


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


def numeric_trace(draft, sources, *, references, number_anchors, citation_clauses):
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
