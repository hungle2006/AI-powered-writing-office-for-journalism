"""Submit one approved Sofia discovery job via the existing private runner journal.

This records dispatch, not search completion. Candidate review stays on Cloud.
"""
import uuid

import private_runner
import search_gateway
from harness_contract import require

TOOL = "runner_submit"
FLAG = "OFFICE_HARNESS_RUNNER_ENABLED"
PROTOCOL = "office.harness-runner-submit.v1"


def configured_destination(owner, env):
    require(env.get(FLAG) == "1" and env.get(private_runner.JOURNAL_FLAG) == "1",
            "Runner riêng chưa được bật cho Harness", 503)
    try:
        owners = {str(uuid.UUID(item.strip())) for item in env.get("OFFICE_SEARCH_OWNERS", "").split(",") if item.strip()}
    except ValueError:
        require(False, "Cấu hình quyền Search không hợp lệ", 503)
    require(owner in owners, "Tài khoản chưa được cấp quyền Search", 403)
    try:
        repo, *_ = private_runner.configuration(env)
    except private_runner.RunnerProblem as exc:
        require(False, str(exc), exc.status)
    return repo


def configured(owner, env):
    from scientific_runtime import EngineProblem
    try:
        configured_destination(owner, env)
        return True
    except EngineProblem:
        return False


def disclosure(owner, parameters, env):
    return {"destination": configured_destination(owner, env),
            "action": "search_runner_start", "public_value": parameters["query"],
            "data_sent": "public_query_only", "result_scope": "submission_only"}


def execute(owner, approved, token, bridge, account, env):
    require(token is not None, "Chỉ gửi job từ phiên đã xác thực", 403)
    require(approved["destination"] == configured_destination(owner, env),
            "Đích runner đã thay đổi", 409)
    request = {"action": "search_runner_start", "expected_owner": owner, "consent": True,
               "destination": approved["destination"], "query": approved["public_value"]}
    def checked_bridge(action, **fields):
        try:
            return bridge(action, **fields)
        except account.Problem as exc:
            raise search_gateway.Problem(exc.status, "Không xác minh được checkpoint runner") from None
    out = search_gateway.dispatch(request, token, checked_bridge, account.owner_for, env)
    require(isinstance(out, dict) and out.get("status") == "queued" and private_runner.valid_run(out.get("run_id"))
            and type(out.get("expires_at")) is int, "Chưa xác minh mã job; không tự gửi lại", 502)
    # The owner-bound ticket remains in the private runner recovery path. Never
    # store it in Harness results, hand it to a model, or copy result artifacts.
    return {"schema": PROTOCOL, "status": "queued", "run_id": out["run_id"],
            "expires_at": out["expires_at"], "verification": "submission_only_not_research"}
