"""Owner-gated, read-only GitHub repository browsing. No credential reaches the browser."""
import base64
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler

MAX_RESPONSE = 700_000
MAX_FILE = 160_000
DEFAULT_REPOSITORY = "hungle2006/AI-powered-writing-office-for-journalism"
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
APP_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
PATH_PART = re.compile(r"[^\x00-\x1f\x7f/\\]{1,255}")

class GitHubProblem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

_opener = build_opener(NoRedirect())

def _fetch(endpoint, *, credential=None, body=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "AI-Writing-Office",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if credential:
        headers["Authorization"] = "Bearer " + credential
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request("https://api.github.com" + endpoint,
                      data=json.dumps(body).encode() if body is not None else None,
                      headers=headers, method="POST" if body is not None else "GET")
    try:
        with _opener.open(request, timeout=5) as response:
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise GitHubProblem(413, "Phản hồi GitHub quá dài. Hãy mở mục trực tiếp trên GitHub.")
            return json.loads(raw)
    except HTTPError as error:
        if error.code == 404:
            raise GitHubProblem(404, "Không tìm thấy mục hoặc kho chưa cấp quyền đọc.") from None
        if error.code in (403, 429):
            if error.code == 429 or error.headers.get("X-RateLimit-Remaining") == "0":
                raise GitHubProblem(429, "GitHub đã giới hạn lượt đọc. Hãy thử lại sau.") from None
            raise GitHubProblem(403, "GitHub không cho phép đọc mục này.") from None
        raise GitHubProblem(503, "Chưa đọc được GitHub. Hãy kiểm tra kết nối.") from None
    except (URLError, TimeoutError, ValueError):
        raise GitHubProblem(503, "Chưa đọc được GitHub. Hãy kiểm tra kết nối.") from None

def _repo(value):
    if not isinstance(value, str) or not REPOSITORY.fullmatch(value) or value.split("/")[1] in (".", ".."):
        raise GitHubProblem(400, "Nhập kho theo dạng tài-khoản/tên-kho.")
    return value

def _path(value):
    if not isinstance(value, str) or len(value) > 1024:
        raise GitHubProblem(400, "Đường dẫn tệp không hợp lệ.")
    if not value:
        return ""
    parts = value.split("/")
    if any(p in (".", "..") or not PATH_PART.fullmatch(p) for p in parts):
        raise GitHubProblem(400, "Đường dẫn tệp không hợp lệ.")
    return "/".join(quote(p, safe="") for p in parts)

def _config(env):
    slug = env.get("OFFICE_GITHUB_APP_SLUG", "")
    app_id = env.get("OFFICE_GITHUB_APP_ID", "")
    key = env.get("OFFICE_GITHUB_APP_PRIVATE_KEY", "")
    repo = env.get("OFFICE_GITHUB_PRIVATE_REPOSITORY", "")
    if slug and APP_SLUG.fullmatch(slug) and re.fullmatch(r"[1-9][0-9]{0,15}", app_id) and key:
        try:
            return slug, app_id, key, _repo(repo)
        except GitHubProblem:
            pass
    return None

def describe(env):
    config = _config(env)
    return {
        "default_repository": config[3] if config else DEFAULT_REPOSITORY,
        "install_url": "https://github.com/apps/" + config[0] + "/installations/new" if config else None,
    }

def _jwt(app_id, key):
    # Use the existing google-auth signing implementation; GitHub requires RS256.
    from google.auth import crypt, jwt
    now = int(time.time())
    try:
        signer = crypt.RSASigner.from_string(key.replace("\\n", "\n"))
        return jwt.encode(signer, {"iat": now - 30, "exp": now + 300, "iss": app_id}).decode("ascii")
    except (ValueError, TypeError, UnicodeError):
        raise GitHubProblem(503, "Cấu hình GitHub App chưa hợp lệ.") from None

def _private_credential(repository, config, fetch, signer):
    if not config or repository.lower() != config[3].lower():
        return None
    slug, app_id, key, _ = config
    credential = signer(app_id, key)
    installation = fetch("/repos/" + repository + "/installation", credential=credential)
    if not isinstance(installation, dict):
        raise GitHubProblem(503, "Không xác minh được GitHub App.")
    location = installation.get("account")
    permissions = installation.get("permissions")
    installation_id = installation.get("id")
    if (type(installation_id) is not int or installation_id <= 0 or
        installation.get("app_slug") != slug or str(installation.get("app_id")) != app_id or
        not isinstance(location, dict) or str(location.get("login", "")).lower() != repository.split("/")[0].lower() or
        installation.get("suspended_at") or installation.get("repository_selection") != "selected" or
        not isinstance(permissions, dict) or permissions.get("contents") != "read" or
        any(value not in ("read","none") for value in permissions.values())):
        raise GitHubProblem(403, "GitHub App phải chỉ đọc và chỉ cài vào kho đã chọn.")
    receipt = fetch("/app/installations/" + str(installation_id) + "/access_tokens", credential=credential,
                    body={"repositories": [repository.split("/")[1]], "permissions": {"contents": "read"}})
    token = receipt.get("token") if isinstance(receipt, dict) else None
    grants = receipt.get("permissions") if isinstance(receipt, dict) else None
    repos = receipt.get("repositories") if isinstance(receipt, dict) else None
    if (not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{10,4096}", token) or
        not isinstance(grants, dict) or grants.get("contents") != "read" or
        any(access not in ("read", "none") for access in grants.values()) or
        (repos is not None and (not isinstance(repos, list) or len(repos) != 1 or
         not isinstance(repos[0], dict) or str(repos[0].get("full_name", "")).lower() != repository.lower()))):
        raise GitHubProblem(503, "Chưa xác minh được quyền đọc GitHub.")
    return token

def inspect(data, env, *, fetch=_fetch, signer=_jwt):
    if set(data) - {"action", "repository", "path"}:
        raise GitHubProblem(400, "Yêu cầu GitHub không hợp lệ.")
    repository = _repo(data.get("repository"))
    path = data.get("path", "")
    encoded_path = _path(path)
    credential = _private_credential(repository, _config(env), fetch, signer)
    base = "/repos/" + repository
    source = fetch(base, credential=credential)
    if (not isinstance(source, dict) or str(source.get("full_name", "")).lower() != repository.lower() or
        not isinstance(source.get("default_branch"), str) or not 1 <= len(source["default_branch"]) <= 255 or
        source.get("private") is True and not credential):
        raise GitHubProblem(503, "Không xác minh được kho GitHub.")
    entries = fetch(base + "/contents" + ("/" + encoded_path if encoded_path else ""), credential=credential)
    result = {"repository": repository, "url": "https://github.com/" + repository,
              "branch": source["default_branch"], "path": path,
              "access": "github_app_read_only" if credential else "public_read_only"}
    if isinstance(entries, list):
        items = []
        for item in entries[:160]:
            if not isinstance(item, dict) or item.get("type") not in ("dir", "file") or item.get("submodule_git_url"):
                continue
            item_path = item.get("path")
            name = item.get("name")
            if (not isinstance(item_path, str) or not isinstance(name, str) or
                item_path != (path + "/" if path else "") + name or "/" in name):
                continue
            try:
                _path(item_path)
            except GitHubProblem:
                continue
            items.append({"name": name, "path": item_path, "kind": item["type"]})
        return {**result, "kind": "directory", "items": items, "truncated": len(entries) > 160}
    if (not isinstance(entries, dict) or entries.get("type") != "file" or entries.get("path") != path or
        entries.get("encoding") != "base64" or type(entries.get("size")) is not int or
        not 0 <= entries["size"] <= MAX_FILE or entries.get("submodule_git_url")):
        raise GitHubProblem(415, "Chỉ xem được tệp văn bản UTF-8 tối đa 160 KB. Hãy mở tệp khác trực tiếp trên GitHub.")
    try:
        raw = base64.b64decode("".join(entries["content"].split()), validate=True)
        if len(raw) != entries["size"] or b"\x00" in raw:
            raise ValueError()
        text = raw.decode("utf-8")
    except (KeyError, TypeError, AttributeError, ValueError):
        raise GitHubProblem(415, "Tệp này không phải văn bản UTF-8.") from None
    return {**result, "kind": "file", "text": text}
