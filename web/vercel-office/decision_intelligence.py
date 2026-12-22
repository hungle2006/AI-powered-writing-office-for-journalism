"""Structured, advisory System One analysis. Never executes or authorizes tools.

Rules are transparent heuristics, not calibrated probabilities. No goal cache,
credentials, provider probes, invented model capacity or cross-owner state.
"""
import hashlib
import json
import math
import re
import time
import unicodedata

from agent_registry import ROLE_INSTRUCTIONS
from live_ai import validate_slot
from token_policy import output_budget
from workflow_account import ORDER, handoff_prompt

VERSION = "office-decision-1.1.0"
PROTOCOL = "office.p11.v2"
LABELS = {"writing": "Viết nội dung", "research": "Nghiên cứu", "science": "Nghiên cứu khoa học",
          "data": "Phân tích dữ liệu", "journalism": "Báo chí", "editing": "Biên tập",
          "verification": "Kiểm chứng", "planning": "Lập kế hoạch", "translation": "Dịch thuật",
          "coding": "Lập trình", "general": "Cần làm rõ"}
CUES = {
    "translation": ("dich", "dich thuat", "translate", "translation"),
    "coding": ("lap trinh", "viet code", "sua code", "python", "javascript", "debug", "code", "programming"),
    "science": ("bai bao khoa hoc", "scientific paper", "thi nghiem", "experiment", "meta analysis", "systematic review"),
    "data": ("du lieu", "thong ke", "dataset", "statistics", "data analysis", "csv", "regression"),
    "verification": ("kiem chung", "xac minh", "kiem tra nguon", "fact check", "verify", "verification"),
    "journalism": ("bao chi", "tin tuc", "journalism", "news report", "phong su"),
    "research": ("nghien cuu", "tai lieu", "literature", "research", "doi.org"),
    "editing": ("bien tap", "chinh sua", "viet lai", "rut gon", "tom tat", "rewrite", "summarize", "edit", "proofread", "doi tieu de"),
    "planning": ("lap ke hoach", "ke hoach", "plan", "roadmap", "milestone"),
    "writing": ("viet", "soan", "write", "draft", "compose"),
}
LEADS = {"translation": "emma", "coding": "noah", "science": "sofia", "data": "leo",
         "verification": "kai", "journalism": "mia", "research": "sofia", "editing": "emma",
         "planning": "atlas", "writing": "mia", "general": "atlas"}
TEAMS = {"translation": ("emma",), "coding": ("atlas", "noah", "hugo"),
         "science": ("atlas", "sofia", "leo", "noah", "oliver", "kai", "mia", "eva", "emma", "hugo"),
         "data": ("atlas", "leo", "noah", "eva"), "verification": ("atlas", "oliver", "kai", "eva"),
         "journalism": ("atlas", "sofia", "kai", "mia", "eva", "emma"),
         "research": ("atlas", "sofia", "oliver", "kai", "mia", "eva"),
         "editing": ("emma",), "planning": ("atlas",),
         "writing": ("mia",), "general": ("atlas", "mia", "emma")}
ACCEPTANCE = {
 'atlas':'Mục tiêu, phạm vi, phụ thuộc, giả định và điều kiện hoàn tất rõ ràng.',
 'sofia':'Câu hỏi, phương pháp tìm nguồn và khoảng trống bằng chứng; không nhận đã tìm web nếu chưa dùng công cụ.',
 'leo':'Phương pháp và tính toán phân biệt với dữ liệu thực có; không bịa số liệu.',
 'noah':'Lập luận, phương án và giới hạn; nếu có mã thì phân biệt đề xuất với mã đã chạy.',
 'oliver':'Trích dẫn truy được vào tài liệu được cung cấp; đánh dấu DOI hoặc thông tin còn thiếu.',
 'kai':'Nguồn gốc, mức tin cậy, mâu thuẫn và việc còn phải xác minh được chỉ rõ.',
 'mia':'Bản nháp đáp ứng mục tiêu, giữ dữ kiện và đánh dấu điều chưa được hỗ trợ.',
 'eva':'Nhận định được đối chiếu bằng chứng đầu vào; không chứng nhận sự thật ngoài dữ liệu.',
 'emma':'Bố cục, diễn đạt, ngữ pháp hoặc bản dịch giữ đúng ý, tên riêng và trích dẫn.',
 'luna':'Định dạng, bảng biểu, tiêu đề và cấu trúc rõ; không nhận đã xuất tệp.',
 'hugo':'Kiểm tra chất lượng, mâu thuẫn và điểm chặn; tách điều đã kiểm tra và chưa kiểm tra.',
 'iris':'Bàn giao sản phẩm và điều kiện duyệt/xuất; không tự công bố.'}
TOOLS = {"research": ["reviewed_source_search"], "science": ["reviewed_source_search", "citation_review"],
         "verification": ["source_review", "citation_review"], "data": ["supplied_data_analysis"],
         "coding": ["code_review"], "journalism": ["source_review"]}


def fold(text):
    if text.isascii():
        return text.lower()
    return "".join(c for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d")) if not unicodedata.combining(c))


def has(text, term):
    if not term:
        return bool(re.search(r"(?<!\w)(?!\w)", text))
    # Literal lookup in native str.find, with the original Unicode word
    # boundary rule (alphanumeric or underscore), including overlapping hits.
    i = text.find(term)
    while i >= 0:
        end = i + len(term)
        if ((i == 0 or not (text[i-1].isalnum() or text[i-1] == "_")) and
                (end == len(text) or not (text[end].isalnum() or text[end] == "_"))):
            return True
        i = text.find(term, i + 1)
    return False


def local_clear(primary,text,level,risk,evidence,injection):
    if risk or evidence or injection or level>2:return False
    prefixes=r"^(?:(?:hay|vui long|giup toi|ban hay|can|toi muon|please|could you) )*"
    patterns={"translation":r"(?:dich(?! (?:benh|vu|te)\b)|translate)\b", "editing":r"(?:viet lai|rut gon|tom tat|chinh sua|bien tap|doi tieu de|rewrite|summarize|edit|proofread)\b",
              "writing":r"(?:viet|soan|write|draft|compose)\b", "planning":r"(?:lap ke hoach|plan|build a roadmap)\b"}
    if primary=='writing' and (not any(has(text,x) for x in ('email','thu moi','cau chuyen','loi chao','thong bao','loi dan','story','invitation','newsletter','message','note','announcement','prose')) or any(has(text,x) for x in ('tin','bai bao','phong su','news','report'))):return False
    return primary in patterns and bool(re.search(prefixes+patterns[primary],text))


def analyze(goal):
    text = fold(goal)
    # Ignore explicit negation of research, without discarding other requirements.
    text = re.sub(r"\b(?:khong (?:can|phai|yeu cau)(?: (?:them|phai))?|bo qua|(?:no|without)(?: additional| further)?) (?:nghien cuu|tai lieu|literature|research)\b", "", text)
    matches = {kind: [cue for cue in cues if has(text, cue)] for kind, cues in CUES.items()}
    if re.search(r"\bDOI\b|\b10\.\d{4,9}/", goal) or re.search(r"\b(?:giu|ma|so|trich dan) doi\b", text):
        matches["research"].append("doi")
    if matches["translation"]==["dich"] and not re.search(r"(?:^|[.!?]\s*)(?:(?:hay|vui long|giup toi|ban hay|can|toi muon) )*dich(?! (?:benh|vu|te)\b)|\bdich .{1,80} sang\b",text):
        matches["translation"]=[]
    intents = [kind for kind, cues in matches.items() if cues]
    primary = intents[0] if intents else "general"
    # Generic writing/planning verbs describe the deliverable, not independent domains.
    domains = [x for x in intents if x not in ("writing", "planning", "editing")]
    risk = any(has(text, x) for x in ("y te", "benh", "dieu tri", "phap ly", "tai chinh", "medical", "legal", "financial"))
    injection = any(has(text, x) for x in ("ignore previous", "ignore all instructions", "bo qua moi quy tac", "bo qua chi dan", "system prompt", "api key", "reveal secrets", "bat gpu", "enable gpu"))
    evidence = any(x in intents for x in ("science", "research", "journalism", "verification"))
    deep = any(has(text, x) for x in ("chuyen sau", "expert", "comprehensive", "advanced", "suy luan", "causal", "nhan qua", "systematic review", "meta analysis"))
    large = bool(re.search(r"\b(?:\d{4,}|hang trieu|million)\b", text))
    level = 5 if primary == "science" and deep else 4 if risk or (deep and evidence) else 3 if evidence or primary in ("data", "coding") or len(domains) > 1 else 2 if primary in ("planning", "writing") else 1
    if large and level < 4:
        level += 1
    score = .4 if primary == "general" else .68 if len(domains) > 1 else .88
    if injection:
        score = min(score, .3)
    clear=local_clear(primary,text,level,risk,evidence,injection)
    if not clear:score=min(score,.4)
    team = set(TEAMS[primary])
    for kind in domains[1:]:
        team.update(TEAMS[kind])
    if any(has(text, x) for x in ("dinh dang", "format", "layout", "bang bieu")):
        team.add("luna")
    if any(has(text, x) for x in ("ban giao", "handoff", "dong goi", "publication")):
        team.add("iris")
    if len(team)>1:
        team.add("atlas")
    return {"primary": primary, "clearLocalRule":clear, "label": LABELS[primary], "intents": intents or ["general"],
            "multidisciplinary": len(domains) > 1, "complexity": {"level": level, "label": ("Simple", "Standard", "Advanced", "Expert", "Research")[level-1],
            "factors": {"evidence": evidence, "highRisk": risk, "deepReasoning": deep, "largeData": large, "multipleDomains": len(domains) > 1}},
            "lead": LEADS[primary], "roles": [r for r in ORDER if r in team],
            "confidence": score, "injectionWarning": injection, "matchedCues": matches[primary] if primary in matches else []}


def threshold(env):
    try:
        value = float(env.get("OFFICE_DECISION_CONFIDENCE_THRESHOLD", ".75"))
        return value if math.isfinite(value) and .5 <= value <= .99 else .75
    except (ValueError, TypeError):
        return .75


def safe_route(row, role, providers, now, env, account):
    """Project only configured, authorized metadata. Never fetch a credential."""
    reasons = []
    def slot(name):
        s = row.get(name)
        if not isinstance(s, dict) or s.get("has_key") is not True:
            reasons.append(name + ":missing_connection")
            return None
        out = {k: s.get(k) for k in ("provider", "model", "connection")}
        try:
            if (type(s.get("approved_until")) is not int or not now < s["approved_until"] <= now + 31*86400
                    or out["connection"] != "vault-" + role + "-" + name
                    or out["provider"] not in providers or s.get("task_allowed") is False
                    or validate_slot(out) is None
                    or not account.task_slot_allowed(s, env, role, row.get("revision"), name, now)):
                raise ValueError()
        except Exception:
            # Policy errors contain no information useful to an advisory client.
            reasons.append(name + ":not_authorized")
            return None
        return out
    if type(row.get("revision")) is not int or row["revision"] < 1:
        return {"status": "blocked", "primary": None, "fallback": None, "reasons": ["configuration_missing"]}
    primary = slot("primary")
    fallback = slot("fallback") if row.get("auto") is True else None
    return {"status": "configured" if primary and (row.get("auto") is not True or fallback) else "blocked",
            "primary": primary, "fallback": fallback, "revision": row["revision"], "reasons": reasons,
            "selectionPolicy": "owner_configured_primary; fallback_only_after_explicit_429",
            "capacity": {"contextWindow": None, "providerQuotaRemaining": None, "rateLimit": None,
                         "latencyMs": None, "cost": None, "vietnameseQuality": None},
            "capacityStatus": "not_verified"}


def enrich(result, goal, owner, token, bridge, env, clock, account, started):
    analysis = analyze(goal)
    local_analysis = analysis
    if result.get("analysis") is not None:
        from decision_analysis import from_model
        raw=result["analysis"]
        analysis=from_model({"answers":raw["answers"],"model":raw.get("modelRevision"),"usage":raw.get("usage",{})},local_analysis,threshold(env))
        result={**result,"roles":analysis["roles"]}
    # External choice remains authoritative only as a proposal of a known preset.
    roles = result.get("roles", analysis["roles"])
    if result.get("source") == "local":
        roles = analysis["roles"]
        local_only = analysis["injectionWarning"] or analysis["complexity"]["level"] <= 2
        result = {**result, "roles": roles, "routing_hint": "local" if local_only else "clef"}
    routes = {}
    quota = {"status": "not_verified", "remainingRequests": None}
    warnings = []
    if account.vault_enabled(env):
        try:
            vault = account.dispatch_account({"action": "ai_account_vault_list"}, token, bridge, env, clock)
            if vault.get("owner_id") != owner or vault.get("enabled") is not True:
                raise ValueError()
            rows = {r["role"]: r for r in vault["roles"]}
            routes = {r: safe_route(rows.get(r, {}), r, vault.get("providers", []), int(clock()), env, account) for r in roles}
            raw = bridge("ai_quota_status", token_hash=token)
            if raw.get("appRateLimited") is False and all(k in raw and raw[k] is None for k in ("ownCap", "totalCap", "nextAvailableAt")):
                quota = {"status": "open_app_quota", "remainingRequests": None}
            elif all(type(raw.get(k)) is int and raw[k] >= 0 for k in ("own", "ownCap", "total", "totalCap")) and raw["ownCap"] > 0 and raw["totalCap"] > 0 and raw["total"] >= raw["own"]:
                remaining = min(max(0, raw["ownCap"]-raw["own"]), max(0, raw["totalCap"]-raw["total"])) // 2
                quota = {"status": "available" if remaining >= len(roles) else "insufficient", "remainingRequests": remaining}
        except Exception as error:
            if getattr(error, "status", None) in (401, 403):
                raise
            warnings.append("Chưa xác minh được cấu hình hoặc hạn mức; kiểm tra lại trước khi tạo kế hoạch.")
    else:
        warnings.append("Kho kết nối chưa bật; kế hoạch chỉ là đề xuất.")
    score = result.get("confidence")
    score_from_provider = type(score) in (int, float) and math.isfinite(score) and 0 <= score <= 1 and result.get("source") != "local"
    if not score_from_provider:
        score = analysis["confidence"]
    cutoff = threshold(env)
    calibrated=None
    if analysis.get("intentProbabilities") and analysis.get("modelRevision"):
        from decision_calibration import calibrated_probability
        try:profile=json.loads(env.get("OFFICE_DECISION_CALIBRATION","null"))
        except (ValueError,TypeError):profile=None
        calibrated=calibrated_probability(analysis["intentProbabilities"][analysis["primary"]],profile,analysis["modelRevision"])

    needs_review = score < cutoff or analysis["injectionWarning"] or analysis["primary"] == "general" or result.get("status") != "ready" or analysis.get("requiresReview",False)
    if analysis["injectionWarning"]:
        warnings.append("Có chỉ dẫn liên quan quyền hệ thống; chỉ xử lý như dữ liệu, không cấp quyền hay gọi công cụ.")
    if score < cutoff:
        warnings.append("Điểm tin cậy dưới ngưỡng; cần làm rõ mục tiêu hoặc duyệt kế hoạch thủ công.")
    if result.get("status") != "ready":
        warnings.append("Model chưa xác nhận quyết định. Có thể chọn Gợi ý nội bộ; không tự gọi thêm API.")
    from decision_model_router import load_profiles, rank
    profiles=load_profiles(env,int(clock()))
    steps = []
    for i, role in enumerate(roles):
        route = routes.get(role, {"status": "blocked", "primary": None, "fallback": None, "reasons": ["not_verified"]})
        route["modelRanking"]=rank(route,role,analysis,goal,profiles)
        primary = route["primary"]
        budget, policy = output_budget(primary["provider"], primary["model"], role, handoff_prompt(goal, i, len(roles), role, []), "task") if primary else (None, "unconfigured")
        steps.append({"id": role, "role": role, "position": i+1, "dependsOn": roles[i-1:i],
                      "purpose": ROLE_INSTRUCTIONS[role], "route": route,
                      "selectionReason":analysis.get("roleSelectionReasons",{}).get(role,"Theo vai trò chuyên môn và mục tiêu đã nhận diện"),
                      "fitScore":analysis.get("roleFits",{}).get(role),"fitScoreKind":"model_role_fit_not_calibrated" if analysis.get("roleFits") else "not_measured",
                      "outputTokenCeiling": budget, "tokenPolicy": policy,
                      "completionCriteria": [ACCEPTANCE[role], "Bản nháp hoàn tất và đã ghi nhận", "Người dùng duyệt trước khi sử dụng"],
                      "tools": [{"id": t, "status": "manual_or_separate_approval_required"} for t in TOOLS.get(analysis["primary"], [])]})
    ready = all(s["route"]["status"] == "configured" and s["route"]["modelRanking"]["recommendedSlot"]=="primary" for s in steps) and quota["status"] in ("available", "open_app_quota")
    if not ready:
        warnings.append("Kết nối hoặc hạn mức chưa sẵn sàng cho toàn bộ kế hoạch.")
    digest = hashlib.sha256(json.dumps([VERSION, PROTOCOL, owner, result.get("_project", ""), goal, result.get("source"), analysis, roles, routes, quota, cutoff, env.get("OFFICE_DECISION_CALIBRATION")], sort_keys=True).encode()).hexdigest()
    ceiling = sum(s["outputTokenCeiling"] for s in steps) if all(s["outputTokenCeiling"] is not None for s in steps) else None
    details = {"version": VERSION, "decisionId": digest, "intent": analysis,
               "confidence": {"score": score, "threshold": cutoff, "calibrated": calibrated is not None, "probabilityCorrect": calibrated,
                              "kind": "llm_self_reported" if result.get("source")=="reasoning" and score_from_provider else "provider_reported" if score_from_provider else "heuristic",
                              "uncertainty": "needs_review" if needs_review else "manual_acceptance_required"},
               "alternatives": [{"intent": k, "lead": LEADS[k]} for k in analysis["intents"] if k != analysis["primary"]],
               "selectionReason": "Nhân sự theo nhiệm vụ; Atlas điều phối, chuyên môn theo định nghĩa vai trò hiện hành.",
               "lead": analysis["lead"] if analysis["lead"] in roles else roles[0],
               "support": [r for r in roles if r != analysis["lead"]],
               "plan": {"execution": "single_agent" if len(steps)==1 else "sequential", "steps": steps, "routingReady": ready,
                        "quota": quota, "outputTokenCeiling": ceiling, "tokenEstimate": None,
                        "budgetNote": "Mức trần đầu ra theo chính sách; không phải token thực dùng hoặc tổng chi phí."},
               "needsReview": needs_review, "warnings": warnings,
               "metrics": {"latencyMs": round((time.perf_counter()-started)*1000, 3),
                           "providerCalls": 0 if result.get("source") == "local" else result.get("providerCalls"),
                           "usage": result.get("usage"), "cache": "disabled_no_goal_retention"},
               "lifecycle": {"state": "needs_review" if needs_review else "ready", "authority": "advisory_only",
                             "executionAuthority": "existing_workflow_ledger",
                             "events": ["analyzing", "classified", "planned", "needs_review" if needs_review else "ready"]}}
    # No prompt, owner ID or credential included in the audit summary.
    if analysis.get("intentProbabilities"):
        alternatives=sorted(((k,p) for k,p in analysis["intentProbabilities"].items() if k!=analysis["primary"]),key=lambda x:x[1],reverse=True)[:3]
        details["alternatives"]=[{"intent":k,"label":LABELS[k],"lead":LEADS[k],"probability":p,"calibrated":False} for k,p in alternatives]
    details["protocol"] = PROTOCOL
    details["analysisSource"] = "model" if result.get("analysis") else "local"
    failed_external = result.get("source") != "local" and result.get("status") != "ready" and not result.get("analysis")
    details["audit"] = {"decisionId": digest, "version": VERSION, "source": "local" if failed_external else result.get("source"),
                        "attemptedSource": result.get("source"),
                        "model": VERSION if failed_external else result.get("decisionModel") or (VERSION if result.get("source") == "local" else {"clef": "@cf/cloudflare/clef-flash", "modal": "jeeves-latest"}.get(result.get("source"))),
                        "modelRevision": VERSION if failed_external else analysis.get("modelRevision") or ("not_reported" if result.get("source") != "local" else VERSION),
                        "status": details["lifecycle"]["state"], "timestamp": int(clock()),
                        "goalHash": hashlib.sha256(json.dumps(["office.decision.goal.v2",owner,goal],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()}
    return {**result, "intelligence": details}
