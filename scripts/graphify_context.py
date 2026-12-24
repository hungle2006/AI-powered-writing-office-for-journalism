"""Refresh the official code-only Graphify graph and a compact agent context."""
import collections
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "graphify-out"
VERSION = "0.9.130"

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, encoding="utf-8", timeout=30).strip()

def source_path(value):
    if not isinstance(value, str) or not value:
        return None
    p = Path(value)
    if p.is_absolute():
        try:
            p = p.relative_to(ROOT)
        except ValueError:
            return None
    if ".." in p.parts:
        return None
    return p.as_posix()

def main():
    env = dict(os.environ, GRAPHIFY_BACKEND="none", GRAPHIFY_QUERY_LOG_DISABLE="1",
               GRAPHIFY_OUT="graphify-out")
    sha = git("rev-parse", "HEAD")
    dirty = bool(git("status", "--porcelain", "--untracked-files=normal"))
    for args in (("--version",), ("extract", ".", "--code-only"), ("cluster-only", ".")):
        subprocess.run([sys.executable, "-m", "graphify", *args], cwd=ROOT, env=env, check=True, timeout=300)
    graph = json.loads((OUT / "graph.json").read_text(encoding="utf-8"))
    if graph.get("graph", {}).get("graphify_version") != VERSION:
        raise RuntimeError("Unexpected Graphify version; use tools/graphify/requirements.txt")
    nodes, links = graph["nodes"], graph["links"]
    if not nodes or not links:
        raise RuntimeError("Empty Graphify graph")
    if graph.get("built_at_commit") != sha:
        # Upstream may record a short SHA. Accept only a nonempty matching prefix.
        stamp = graph.get("built_at_commit")
        if not isinstance(stamp, str) or len(stamp) < 7 or not sha.startswith(stamp):
            raise RuntimeError("Graph SHA does not match checkout")
    if not (OUT / "GRAPH_REPORT.md").is_file() or not (OUT / "graph.html").is_file():
        raise RuntimeError("Incomplete upstream output")
    known = {n["id"]: source_path(n.get("source_file")) for n in nodes}
    counts = collections.Counter()
    deps = collections.defaultdict(collections.Counter)
    for link in links:
        confidence = link.get("confidence", "UNKNOWN")
        counts[confidence] += 1
        a, b = known.get(link["source"]), known.get(link["target"])
        if a and b and a != b:
            deps[(a, b)][confidence] += 1
    rows = [{"source": a, "target": b, "confidence_counts": dict(sorted(c.items()))}
            for (a, b), c in sorted(deps.items())]
    (OUT / "FILE_DEPENDENCIES.json").write_text(json.dumps(
        {"source_revision": sha, "dirty": dirty, "links": rows}, ensure_ascii=False,
        indent=2) + "\n", encoding="utf-8")
    (OUT / "SOURCE_REVISION.json").write_text(json.dumps(
        {"commit": sha, "dirty": dirty, "graphify_version": VERSION,
         "mode": "code-only", "backend": "none"}, indent=2) + "\n", encoding="utf-8")
    degree = collections.Counter()
    neighbors = collections.defaultdict(collections.Counter)
    for (a, b), c in deps.items():
        total = sum(c.values())
        degree[a] += total
        degree[b] += total
        neighbors[a][b] += total
        neighbors[b][a] += total
    try:
        changed = git("diff", "--name-only", "HEAD^", "HEAD").splitlines()
    except subprocess.CalledProcessError:
        changed = []
    lines = ["# Agent context — AI Writing Office", "", f"Source commit: {sha}",
             f"Dirty at start: {str(dirty).lower()}", "Graphify: " + VERSION + " · code-only · backend none",
             f"Nodes: {len(nodes)}; edges: {len(links)}; cross-file pairs: {len(rows)}",
             "Edge confidence: " + ", ".join(f"{k}={v}" for k,v in sorted(counts.items())),
             "", "## Most connected files (static cross-file edge counts; includes tests)",
             *[f"- {p}: {n}" for p,n in degree.most_common(15)],
             "", "## Last commit vs first parent (not the full PR history)"]
    for path in changed[:25]:
        adjacent = ", ".join(f"{p} ({n})" for p,n in neighbors[path].most_common(5))
        lines.append(f"- {path}: {adjacent or 'no mapped cross-file neighbors; inspect source'}")
    if len(changed) > 25:
        lines.append(f"- {len(changed)-25} more changed files; use git diff.")
    if not changed:
        lines.append("- No first-parent diff available.")
    lines += ["", "Read FILE_DEPENDENCIES.json for full file-level relationships. Use scoped Graphify queries and verify source.",
              "Static graph only: inferred edges, runtime/dynamic calls and unsupported inputs need direct checks.",
              "No provider calls, user data or runtime deployment are part of this report."]
    report = "\n".join(lines) + "\n"
    (OUT / "AGENT_CONTEXT.md").write_text(report, encoding="utf-8")
    print(report)

if __name__ == "__main__":
    main()
