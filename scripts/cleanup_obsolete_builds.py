"""One-time cleanup of reviewed obsolete build IDs. Never removes source, tags, runs or active release."""
import json, os, pathlib, re, sys, urllib.request, urllib.error
from urllib.parse import urlsplit

ROOT=pathlib.Path(__file__).resolve().parents[1]
PLAN=json.loads((ROOT/"docs/hybrid/obsolete-build-cleanup-plan.json").read_text())
PIN=json.loads((ROOT/"web/vercel-office/desktop-release.json").read_text())
REPO="hungle2006/AI-powered-writing-office-for-journalism"
API="https://api.github.com/repos/"+REPO
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
opener=urllib.request.build_opener(NoRedirect())
def api(method,path,missing=False):
    if not path.startswith("/") or ".." in path or "?" in path: raise RuntimeError("Invalid API path")
    req=urllib.request.Request(API+path,method=method,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"AWO-reviewed-cleanup"})
    try:
        with opener.open(req,timeout=30) as r:
            if method=="DELETE":
                if r.status!=204: raise RuntimeError("Unexpected deletion response")
                return True
            data=r.read(4_000_001)
            if len(data)>4_000_000: raise RuntimeError("Metadata too large")
            return json.loads(data)
    except urllib.error.HTTPError as e:
        if missing and e.code==404:return None
        raise RuntimeError(f"GitHub {method} {path} returned {e.code}") from None
def require(test,message):
    if not test:raise RuntimeError(message)
def asset_signature(items):
    return sorted((a["id"],a["name"],a["size"],a.get("digest")) for a in items)
def main():
    require(os.environ.get("GITHUB_REPOSITORY")==REPO and os.environ.get("GITHUB_REF_NAME")=="main" and os.environ.get("GITHUB_EVENT_NAME")=="push","Only exact main push may clean")
    require(PLAN["repository"]==REPO and PLAN["scope"]=="obsolete-desktop-and-3d-build-artifacts-only","Unexpected plan")
    def check_head():
        require(api("GET","/branches/main")["commit"]["sha"]==os.environ["GITHUB_SHA"],"Main changed, refuse cleanup")
    check_head()
    require(PIN["release_id"]==PLAN["keep_release_id"] and PIN["asset_id"]==PLAN["keep_release_asset_id"] and PIN["artifact_id"]==PLAN["keep_artifact_id"],"Active pin changed")
    active=api("GET",f'/releases/{PIN["release_id"]}')
    require(active["tag_name"]==PIN["tag"] and active["target_commitish"]==PIN["commit"] and active["draft"] is False,"Current release mismatch")
    assets=[a for a in active["assets"] if a["id"]==PIN["asset_id"]]
    require(len(assets)==1 and assets[0]["name"]==PIN["name"] and assets[0]["size"]==PIN["size_bytes"] and assets[0]["digest"]=="sha256:"+PIN["sha256"] and assets[0]["state"]=="uploaded","Active installer missing or changed")
    a=api("GET",f'/actions/artifacts/{PIN["artifact_id"]}')
    require(a["name"]=="ai-writing-office-windows-x64-research-preview" and a["workflow_run"]["head_sha"]==PIN["commit"],"Active desktop build mismatch")
    old=PLAN["delete_release"]
    require(old["id"]!=PIN["release_id"],"Active release must not be deleted")
    r=api("GET",f'/releases/{old["id"]}',missing=True)
    if r is not None:
        require(r["tag_name"]==old["tag"] and r["target_commitish"]==old["commit"] and r["draft"] is False and asset_signature(r["assets"])==asset_signature(old["assets"]),"Old release changed")
    rows=PLAN["delete_artifacts"]
    keep={x["id"] for x in PLAN["retained"]}|{PIN["artifact_id"]}
    require(len(rows)==len({x["id"] for x in rows}) and not any(x["id"] in keep for x in rows),"Duplicate or retained artifact")
    allowed=re.compile(r"^(ai-writing-office-windows-x64-(?:research-)?preview|v0\d.*|measured-interaction-candidate|atlas-(?:office|v0|rigged-review).*|local-ai-office-preview-v016|living-office-v016|geometry-preflight|hero-review|blender-office)$")
    checked=[]
    for x in rows:
        require(allowed.fullmatch(x["name"]) is not None and x["name"] not in ("rigged-source","ai-foundation"),"Artifact not in approved scope")
        a=api("GET",f'/actions/artifacts/{x["id"]}',missing=True)
        if a is None:continue
        w=a.get("workflow_run") or {}
        require(a["id"]==x["id"] and a["name"]==x["name"] and a["size_in_bytes"]==x["size"] and a.get("digest")==x["digest"] and w.get("id")==x["run_id"] and w.get("head_sha")==x["commit"],f'Artifact changed: {x["id"]}')
        checked.append(x)
    check_head()
    print(f"Preflight verified {len(checked)} old artifacts; preserving installer {PIN['asset_id']} and all retained source IDs.",flush=True)
    deleted=0;size=0
    for x in checked:
        if api("DELETE",f'/actions/artifacts/{x["id"]}',missing=True):
            deleted+=1;size+=x["size"]
            print(f"Deleted artifact {x['id']} {x['name']}",flush=True)
    release_deleted=bool(r is not None and api("DELETE",f'/releases/{old["id"]}',missing=True))
    result={"deleted_artifacts":deleted,"deleted_artifact_bytes":size,"old_release_deleted":release_deleted,"active_artifact":PIN["artifact_id"],"active_release":PIN["release_id"]}
    print("CLEANUP_RESULT "+json.dumps(result),flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f:f.write("## Reviewed build cleanup\n\n```json\n"+json.dumps(result,indent=2)+"\n```\n")
if __name__=="__main__":main()
