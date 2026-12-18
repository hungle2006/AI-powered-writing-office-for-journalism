"""Opt-in compact projection for owner-validated, explicitly selected Harness dependencies.

This is an input filter, never a retrieval, permission, or execution mechanism.
A dependency the compiler does not understand blocks dispatch. No selected primary
text, calculation, citation identifier, or warning is clipped to fit the budget.
"""
import re
from types import MappingProxyType

from harness_context import SCHEMA, exact_groups
from harness_citations import drafting_context
from harness_contract import encoded, require

FLAG = "OFFICE_HARNESS_ROLE_CONTEXT_ENABLED"
PROFILES = MappingProxyType({
    "atlas": "objectives, dependencies, assumptions, blockers",
    "sofia": "research questions, source collection, evidence gaps",
    "leo": "variables, methods, assumptions, computed values",
    "noah": "claims, alternatives, assumptions, conflicting findings",
    "oliver": "titles, authors, dates, citation IDs, DOI",
    "kai": "source provenance, excerpt locations, verification gaps",
    "mia": "requested structure, evidence, computed values, uncertainty",
    "eva": "claims, cited excerpts, numerical and editorial mismatches",
    "emma": "the complete selected text, cited facts, editing constraints",
    "luna": "structure, headings, tables, formatting constraints",
    "hugo": "review findings, unresolved issues, human approval",
    "iris": "selected draft, publication format, approval status",
})
CHECKPOINT = {"evidence_selection", "revision", "handoffs", "skills", "schema", "verification", "context_sha256", "provider_outcome", "diagnostic",
              "llm_calls", "ai_tokens", "recovered"}
SCIENCE = {"schema", "operation", "llm_calls", "ai_tokens", "network_used", "status",
           "project_revision", "evidence_packet"}
STATS = {
    "method", "n", "mean", "median", "sample_sd", "sample_variance", "min", "max", "positive", "negative",
    "ties", "p_value", "median_difference", "pearson_r", "slope", "intercept", "r_squared",
    "chi_square", "df", "expected", "f", "df_between", "df_within", "eta_squared",
    "mean_difference_y_minus_x", "t", "spearman_rho", "cohen_d", "pooled_sd", "n_x", "n_y", "adjusted_p_values",
    "u_statistic", "permutations", "h_statistic", "n_groups", "group_sizes",
    "n_nonzero", "n_zero", "w_statistic", "rank_sum_positive", "rank_sum_negative",
}
POWER_INPUTS = {"planned_sample_size", "standardized_effect", "alpha"}
POWER_FIELDS = POWER_INPUTS | {"method", "power_estimate", "assumed_distribution", "limitation"}
HIT = {"source_id", "evidence_id", "title", "start", "end", "source_sha256", "text",
       "matched_terms", "relevance"}
RECORD = {"doi", "title", "url", "authors", "year", "journal", "verification", "openalex_id",
          "is_retracted"}
NUMERIC_CONTEXT = {"context_warnings", "explicit_unit", "nearby_explicit_year",
                   "explicit_as_of_date", "statistical_qualifier", "explicit_population",
                   "nearby_sample_size", "nearby_denominator"}
TRACE_ITEM = {"line", "column_start", "column_end", "value", "status", "matches"} | NUMERIC_CONTEXT
TRACE_WITNESS = {"source_id", "source_sha256", "start", "end", "text", "value_start",
                 "value_end"} | NUMERIC_CONTEXT
STAT_QUALIFIER = {"quantity", "comparator"}


def _fields(value, allowed, needed=frozenset()):
    require(isinstance(value, dict) and needed <= value.keys() <= allowed,
            "Dạng checkpoint chưa được hỗ trợ; giữ nguyên dữ liệu, không gọi AI", 409)
    return value


def _rows(rows, allowed, needed, internal=frozenset()):
    require(isinstance(rows, list), "Danh sách checkpoint không hợp lệ; không gọi AI", 409)
    return [{key: value for key, value in _fields(row, allowed, needed).items()
             if key not in internal} for row in rows]


def _prospective_power(data):
    from scientific_runtime import EngineProblem
    from scientific_stats import NORMAL_Z_POWER_DISTRIBUTION, normal_z_power_inputs

    _fields(data, SCIENCE | POWER_FIELDS, POWER_FIELDS)
    try:
        normal_z_power_inputs({"method": "normal_z_power_one_sample",
                               **{key: data[key] for key in POWER_INPUTS}})
    except EngineProblem as exc:
        raise EngineProblem(409, "Giả định power dự kiến không hợp lệ; không gọi AI") from exc
    power = data["power_estimate"]
    require(type(power) in (int, float) and 0 <= power <= 1
            and data["assumed_distribution"] == NORMAL_Z_POWER_DISTRIBUTION
            and isinstance(data["limitation"], str) and bool(data["limitation"].strip()),
            "Checkpoint power dự kiến không hợp lệ; không gọi AI", 409)
    return {key: value for key, value in data.items() if key in POWER_FIELDS}


KNOWLEDGE_RECEIPT = {"retrieval_policy", "abstained", "abstention_reason"}
KNOWLEDGE_INTERNAL = {"source_sha256", "matched_terms", "relevance", "query_coverage"}
SOURCE_ID = re.compile(r"S(?:[1-9]|1[0-2])")


def _knowledge(data):
    from scientific_knowledge import MAX_HITS, MAX_PASSAGE, POLICY

    required = KNOWLEDGE_RECEIPT | {"matches", "limitation"}
    _fields(data, SCIENCE | required | {"source_scope"}, required)
    matches = data["matches"]
    require(data["retrieval_policy"] == POLICY and isinstance(matches, list) and len(matches) <= MAX_HITS
            and type(data["abstained"]) is bool and data["abstained"] == (not matches)
            and data["abstention_reason"] == (None if matches else "no_passage_meets_relevance_policy")
            and isinstance(data["limitation"], str) and bool(data["limitation"].strip()),
            "Checkpoint truy xuất tri thức không hợp lệ; không gọi AI", 409)
    scope = data.get("source_scope")
    if "source_scope" in data:
        require(isinstance(scope, list) and 1 <= len(scope) <= 12
                and all(isinstance(value, str) and SOURCE_ID.fullmatch(value) for value in scope)
                and len(set(scope)) == len(scope), "Phạm vi nguồn tri thức không hợp lệ; không gọi AI", 409)
    fields = HIT - KNOWLEDGE_INTERNAL
    excerpts = _rows(matches, HIT | KNOWLEDGE_INTERNAL, fields, KNOWLEDGE_INTERNAL)
    for row in excerpts:
        ident, start, end = row["source_id"], row["start"], row["end"]
        require(isinstance(ident, str) and SOURCE_ID.fullmatch(ident)
                and (scope is None or ident in scope)
                and isinstance(row["evidence_id"], str) and re.fullmatch(r"ev-[a-f0-9]{64}", row["evidence_id"])
                and isinstance(row["title"], str) and isinstance(row["text"], str)
                and type(start) is int and type(end) is int and 0 <= start < end <= 10000
                and end - start == len(row["text"]) <= MAX_PASSAGE,
                "Trích đoạn tri thức ngoài phạm vi hoặc không hợp lệ; không gọi AI", 409)
    return {**{key: value for key, value in data.items() if key in required - {"matches"} | {"source_scope"}},
            "matches": excerpts}


def _science(result, tool):
    allowed = {
        "search": {"registry", "response_sha256", "records"},
        "citation": {"registry", "response_sha256", "records", "editorial_updates"},
        "evidence": {"matches", "document"},
        "knowledge": {"matches"},
        "statistics": STATS,
        "review": {"checks", "citation_audit", "numeric_trace", "requires_human_review"},
        "publication": {"format", "filename", "content", "sha256"},
    }
    required = {
        "search": {"registry", "records"},
        "citation": {"registry", "records"},
        "evidence": {"matches"},
        "knowledge": {"matches"},
        "statistics": set(),
        "review": {"checks", "citation_audit", "numeric_trace", "requires_human_review"},
        "publication": {"format", "filename", "content"},
    }
    data = result.get("scientific")
    require(tool in allowed and isinstance(data, dict) and data.get("schema") == "office.scientific.v1"
            and data.get("operation") == tool, "Kết quả công cụ không khớp checkpoint; không gọi AI", 409)
    if tool == "knowledge" and (KNOWLEDGE_RECEIPT | {"source_scope"}) & data.keys():
        return _knowledge(data)
    if tool == "statistics":
        from scientific_stats import NORMAL_Z_POWER_METHOD
        if data.get("method") == NORMAL_Z_POWER_METHOD:
            return _prospective_power(data)
    _fields(data, SCIENCE | allowed[tool] | {"limitation"}, required[tool] | {"limitation"})
    project = {key: value for key, value in data.items()
               if key not in SCIENCE | {"response_sha256", "sha256"}}
    if tool in ("search", "citation"):
        project["records"] = _rows(data["records"], RECORD, {"doi", "title", "verification"})
        if tool == "citation" and "editorial_updates" in data:
            from scientific_runtime import CROSSREF_NOTICE_TYPES, CROSSREF_NOTICE_SOURCES, doi, EngineProblem
            notice_fields = {"direction", "type", "doi", "source"}
            info = _fields(data["editorial_updates"], {"notices", "limited"}, {"notices", "limited"})
            require(type(info["limited"]) is bool and isinstance(info["notices"], list)
                    and len(info["notices"]) <= 16, "Dữ liệu thông báo DOI không hợp lệ; không gọi AI", 409)
            notices = _rows(info["notices"], notice_fields, notice_fields)
            for n in notices:
                try:
                    safe_doi = n["doi"] is None or doi(n["doi"]) == n["doi"]
                except EngineProblem:
                    safe_doi = False
                require(n["direction"] in ("updated_by", "update_to")
                        and isinstance(n["type"], str) and n["type"] in CROSSREF_NOTICE_TYPES
                        and n["source"] in (*CROSSREF_NOTICE_SOURCES, None) and safe_doi,
                        "Dữ liệu thông báo DOI không hợp lệ; không gọi AI", 409)
            project["editorial_updates"] = {**info, "notices":notices}
    elif tool in ("evidence", "knowledge"):
        project["matches"] = _rows(data["matches"], HIT, {"source_id", "evidence_id", "text"},
                                   {"source_sha256", "matched_terms", "relevance"})
        if "document" in project:
            _fields(project["document"], {"pmcid", "title", "authors", "url", "retrieval_url", "raw_sha256",
                    "document_sha256", "license_url", "retrieved_at", "total_blocks", "first_block",
                    "last_block", "next_block", "extraction_status", "page", "verification"},
                    {"pmcid", "document_sha256", "license_url", "verification"})
    elif tool == "statistics":
        require(bool(STATS & project.keys()), "Kết quả thống kê thiếu giá trị; không gọi AI", 409)
    elif tool == "review":
        # Detailed claim review is displayed from its saved checkpoint. Keep
        # this derived UI report out of the established model-facing contract;
        # the original audit and excerpts remain in the exact preview receipt.
        if isinstance(project.get("citation_audit"), dict):
            project["citation_audit"] = {key: value for key, value in project["citation_audit"].items()
                                         if key != "claim_audit"}
        trace = _fields(data["numeric_trace"], {"status", "items", "truncated", "limitation"}, {"items"})
        items = _rows(trace["items"], TRACE_ITEM, {"value", "status", "matches"})
        for item in items:
            item["matches"] = _rows(item["matches"], TRACE_WITNESS, {"source_id", "text"},
                                    {"source_sha256"})
            for row in (item, *item["matches"]):
                if "statistical_qualifier" in row:
                    _fields(row["statistical_qualifier"], STAT_QUALIFIER, STAT_QUALIFIER)
        project["numeric_trace"] = {**trace, "items": items}
    elif tool == "publication":
        require(data["format"] == "markdown" and isinstance(data["content"], str),
                "Không gửi tệp nhị phân vào model; chọn nguồn bản nháp", 409)
    return project


def _dependency(dep, node):
    result = dep["result"]
    require(isinstance(result, dict) and result.get("schema") == "office.harness-result.v1",
            "Checkpoint không hợp lệ; không gọi AI", 409)
    label = {"task": dep["task_id"], "from": node["role"]}
    if "verification" in result:
        label["verification"] = result["verification"]
    if node["kind"] == "model":
        _fields(result, CHECKPOINT | {"text", "provider", "model"} | ({"scientific"} if result.get('revision') else set()), {"text"})
        require(isinstance(result["text"], str) and bool(result["text"].strip()),
                "Bản nháp bắt buộc chưa có; không gọi AI", 409)
        return {**label, "kind": "draft", "text": result["text"]}
    require(node["kind"] == "tool", "Loại checkpoint không được hỗ trợ; không gọi AI", 409)
    if node["tool"] == "native_search":
        _fields(result, CHECKPOINT | {"native_search"}, {"native_search"})
        # Resolve the actual saved packet; an artifact ID alone is never a
        # model-readable source. Reuse the established excerpt validation and
        # exact citation contract rather than sending the full storage receipt.
        projected, _ = drafting_context({"project": {}, "dependencies": [dep]}, {dep["task_id"]})
        return {**label, "kind": "native_search", "data": {
            "indexed_excerpts": projected["dependencies"][0]["indexed_excerpts"],
            "limitation": "Indexed excerpts retrieved, not independently fact verified.",
        }}
    _fields(result, CHECKPOINT | {"scientific"}, {"scientific"})
    return {**label, "kind": node["tool"], "data": _science(result, node["tool"])}


def compile_context(context, nodes, *, excerpt_ids_only=False):
    """Project explicitly selected dependencies, preserving order and all known facts."""
    role = context["agent_id"]
    require(role in PROFILES, "Vai trò không có hồ sơ ngữ cảnh", 409)
    producers = {node["task_id"]: node for node in nodes}
    require(set(producers) == {dep["task_id"] for dep in context["dependencies"]},
            "Checkpoint phụ thuộc không khớp", 409)
    native_ids = {key for key, node in producers.items() if node.get("tool") == "native_search"}
    if native_ids:
        # Validate the selected packets together so a conflicting evidence ID
        # cannot cross two separately valid predecessor checkpoints.
        drafting_context(context, native_ids)
    handoff = {"v": 1, "profile": role, "focus": PROFILES[role], "goal": context["goal"],
               "inputs": [_dependency(dep, producers[dep["task_id"]]) for dep in context["dependencies"]]}
    project = context["project"]
    instruction = context["instruction"]
    topic = project.get("topic")
    if instruction and instruction != handoff["goal"]:
        handoff["instruction"] = instruction
    if topic and topic not in (handoff["goal"], instruction):
        handoff["topic"] = topic
    # Do not advertise unrelated project labels. Only direct selected
    # excerpts and review numeric matches prove that a label was supplied.
    labels = set()
    for item in handoff["inputs"]:
        data = item.get("data", {})
        for excerpt in data.get("indexed_excerpts", []):
            labels.add(excerpt["citation"][1:-1])
        rows = list(data.get("matches", []))
        for trace in data.get("numeric_trace", {}).get("items", []):
            rows.extend(trace["matches"])
        for row in rows:
            for key in (('evidence_id',) if excerpt_ids_only and row.get('evidence_id') else ('source_id','evidence_id')):
                value=row.get(key)
                if isinstance(value,str) and value:labels.add(value)
    if labels:
        handoff["citation_ids"] = sorted(labels)
    memories = []
    for row in context["selected_memory"]:
        title, content = row.get("title"), row.get("content")
        require(isinstance(title, str) and isinstance(content, str), "Ghi nhớ đã chọn không hợp lệ", 409)
        memories.append({"title": title, "content": content})
    if memories:
        handoff["memory"] = [group[0] for group in exact_groups(memories, lambda row: (row["title"], row["content"]))]
    previous = len(encoded(context).encode("utf-8"))
    return handoff, {
        "schema": SCHEMA, "profile": role, "policy": "role-v1", "unit": "utf8_bytes_not_tokens",
        "raw_context_bytes": previous, "previous_model_context_bytes": previous,
        "compiled_context_bytes": len(encoded(handoff).encode("utf-8")),
        "selected_evidence_count": sum(len(x.get("data", {}).get("matches", [])) +
                                       len(x.get("data", {}).get("indexed_excerpts", []))
                                       for x in handoff["inputs"]),
        "duplicate_memory_count": len(memories) - len(handoff.get("memory", [])),
    }


# Four OA block IDs already exceed 160 characters. Scan complete, nonnested
# groups without crossing a newline or treating ordinary numeric arrays as IDs.
_BRACKETS = re.compile(r"\[([^\[\]\r\n]+)\]")
_LABEL = re.compile(
    r"(?<![\w-])(?:S[0-9]+|PMC[1-9][0-9]{0,9}|oa-[a-f0-9]{64}|ev-[a-z0-9-]+|web-[a-z0-9-]+)(?![\w-])",
    re.IGNORECASE,
)


def has_unselected_citations(text, allowed):
    """Membership check, not claim verification; recognize grouped citations."""
    return any(ref.group() not in allowed for group in _BRACKETS.finditer(text)
               for ref in _LABEL.finditer(group[1]))
