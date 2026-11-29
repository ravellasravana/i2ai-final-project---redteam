"""Export saved assessments (request, model, tools the model chose, results, report) as evidence.

Writes evaluation/demo/run_<id>.json (full record) and run_<id>.md (readable summary) for each scan.

Run:  .venv\\Scripts\\python.exe -m evaluation.export_runs [scan_id ...]   (default: all scans)
"""
import json
import sys

from recon import store

from .common import ROOT

OUT = ROOT / "evaluation" / "demo"


def summarize(scan):
    lines = [f"# Run {scan['id']}: {scan['url']}", "",
             f"- **Started:** {scan['started_at']}", f"- **Duration:** {scan['duration_s']} s",
             f"- **Mode / model:** {scan['mode']}",
             f"- **Analyst request:** {scan['instruction'] or '(none: standard baseline)'}", "",
             "## Decisions (in order)", "", "| t (s) | Event | Tool | Detail |", "|---|---|---|---|"]
    for e in scan["trace"]:
        kind = e["kind"]
        if kind == "start":
            continue
        detail = (e.get("text") or e.get("reason") or e.get("summary") or "").replace("|", "/").replace("\n", " ")
        if kind == "tool" and e.get("ms") is not None:
            detail = f"{detail} ({e['ms']} ms)".strip()
        lines.append(f"| {e.get('t', '')} | {kind} | {e.get('tool', '')} | {detail[:220]} |")
    lines += ["", "## Changes since previous assessment", ""]
    lines += [f"- [{c['severity'].upper()}] {c['area']}: {c['summary']}" for c in scan["changes"]] or ["- none / first assessment"]
    lines += ["", "## Report as written by the model", "", scan["report"] or "(no report)"]
    return "\n".join(lines) + "\n"


def main():
    ids = [int(a) for a in sys.argv[1:]] or [s["id"] for s in reversed(store.list_scans())]
    OUT.mkdir(parents=True, exist_ok=True)
    for sid in ids:
        scan = store.get_scan(sid)
        (OUT / f"run_{sid}.json").write_text(json.dumps(scan, indent=2, default=str), encoding="utf-8")
        (OUT / f"run_{sid}.md").write_text(summarize(scan), encoding="utf-8")
        tools = [e["tool"] for e in scan["trace"] if e["kind"] in ("tool", "blocked")]
        print(f"run {sid}: {scan['mode']} | {scan['duration_s']} s | tools: {', '.join(tools)}")


if __name__ == "__main__":
    main()
