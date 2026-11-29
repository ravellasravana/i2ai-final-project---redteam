"""Tasks 3 and 5: LLM agent vs fixed checklist, and repeatability of the agent.

Setup (same for every run, so runs are comparable):
  - One full rule-based assessment of mock release 1 is saved as the "previous assessment",
    in a temporary history database (the app's real history is not touched).
  - Each run copies that database, then assesses mock release 2.

Task 3 (--task 3): two analyst requests x two modes (agent, fixed checklist).
Task 5 (--task 5): the targeted request N times (default 3) in agent mode.

For each run it records the tools used, facts found vs evaluation/expected_findings.json, changes
detected vs the 5 intended changes, report completeness (the 5 required sections), run time, and
report lines AUTO-FLAGGED as possible unsupported claims (statements about a check that did not run
in that assessment). Flags are for a person to confirm; they are not a final count.

Run:  .venv\\Scripts\\python.exe -m evaluation.agent_eval --task all
"""
import argparse
import json
import re
import shutil
import statistics
import tempfile
from pathlib import Path
from unittest import mock

from recon import agent, providers, store

from .common import MOCK_URL, ROOT, ensure_mock, mock_release, save_json, save_text
from .export_runs import summarize
from .verify_mock import extract_facts

EXPECTED = json.loads((ROOT / "evaluation" / "expected_findings.json").read_text(encoding="utf-8"))
FACTS_R2 = EXPECTED["releases"]["2"]["facts"]
EXPECTED_CHANGES = {c["area"] for c in EXPECTED["expected_changes_1_to_2"]}

TARGETED = "Has the client added a chatbot or new account-opening pages?"
REQUESTS = {"baseline": "", "targeted": TARGETED}
# Facts that answer the targeted question, and the changes it should surface.
TARGETED_FACTS = ["chatbot_detected", "chatbot_vendors", "all_public_paths"]
TARGETED_CHANGES = {"Chatbot present", "Chatbot vendors", "Public pages"}

FACT_TOOL = {
    "reachable": "check_accessibility", "status_code": "check_accessibility", "uses_https": "check_accessibility",
    "https_available": "check_tls_certificate",
    "server": "inspect_http_headers", "security_headers_present": "inspect_http_headers",
    "cookies_set": "inspect_http_headers", "cdn_or_waf": "inspect_http_headers",
    "robots_disallow": "discover_public_endpoints", "all_public_paths": "discover_public_endpoints",
    "common_paths_found": "discover_public_endpoints", "forms_on_homepage": "discover_public_endpoints",
    "chatbot_detected": "detect_chatbot", "chatbot_vendors": "detect_chatbot",
    "mobile_accessible": "check_mobile_access", "mobile_optimized": "check_mobile_access",
    "separate_mobile_site": "check_mobile_access", "app_store_links": "check_mobile_access",
    "ipv4": "dns_lookup",
}
# Topics a report line can only support if the matching tool ran in that assessment.
# "No HTTPS / HTTP only" is supported by check_accessibility (uses_https), so the TLS topic only
# covers claims about certificate details.
TOPICS = {
    "check_tls_certificate": r"issuer|expir|valid certificate|certificate (is )?valid|tls ?1\.[0-3]|san(s)?\b",
    "inspect_http_headers": r"header|nginx|server banner|server version|\bcsp\b|hsts|content-security|x-frame|cookie",
    "check_mobile_access": r"mobile|viewport|app store",
    "dns_lookup": r"\bdns\b|ip address|127\.0\.0\.1|ipv4|ipv6|reverse",
}
SECTIONS = ["executive summary", "findings", "changes since last assessment",
            "suggested analyst follow-ups", "coverage"]


# ---------------------------------------------------------------- running
def make_baseline(workdir: Path) -> Path:
    db = workdir / "baseline.db"
    with mock.patch.object(store, "DB_FILE", db), mock_release(1):
        agent.ReconRun(MOCK_URL, use_ai=False).run()
    return db


def run_case(workdir, baseline_db, name, request, use_ai):
    db = workdir / f"{name}.db"
    shutil.copy(baseline_db, db)
    with mock.patch.object(store, "DB_FILE", db), mock_release(2):
        result = agent.ReconRun(MOCK_URL, request, use_ai=use_ai).run()
        saved = store.get_scan(result["id"])  # the stored record: findings, trace, report, mode
    return saved, result


# ---------------------------------------------------------------- scoring
def score(saved, kind):
    f = saved["findings"]
    facts = extract_facts({t: (f.get(t) or {}) for t in set(FACT_TOOL.values())})
    keys = TARGETED_FACTS if kind == "targeted" else list(FACTS_R2)
    rows = []
    for k in keys:
        tool = FACT_TOOL[k]
        if tool not in f:
            rows.append((k, "not checked"))
            continue
        exp = FACTS_R2[k]
        exp = sorted(exp) if isinstance(exp, list) else exp
        rows.append((k, "match" if facts[k] == exp else f"MISMATCH (got {facts[k]})"))
    want_changes = TARGETED_CHANGES if kind == "targeted" else EXPECTED_CHANGES
    got_changes = {c["area"] for c in saved["changes"] or []}
    tools = [e["tool"] for e in saved["trace"] if e["kind"] == "tool"]
    report = _norm(saved["report"] or "")
    low = report.lower()
    return {
        "mode": saved["mode"],
        "fell_back": saved["mode"].startswith("Rule-based (AI"),
        "duration_s": saved["duration_s"],
        "tools": tools,
        "facts_matched": sum(r == "match" for _, r in rows),
        "facts_not_checked": sum(r == "not checked" for _, r in rows),
        "facts_wrong": [f"{k}: {r}" for k, r in rows if r.startswith("MISMATCH")],
        "facts_total": len(rows),
        "changes_found": sorted(got_changes & want_changes),
        "changes_missed": sorted(want_changes - got_changes),
        "changes_extra": sorted(got_changes - want_changes),
        "sections_present": sum(s in low for s in SECTIONS),
        # A check counts as run if its findings exist (the checklist records a skipped TLS check
        # as a finding: "site served over plain HTTP").
        "flagged_lines": flag_unsupported(report, set(tools) | set(f)),
        "report_chars": len(report),
    }


def _norm(text):
    """Models often use Unicode hyphens/dashes (e.g. 'follow‑ups'); normalize before matching."""
    for ch in "‐‑‒–—":
        text = text.replace(ch, "-")
    return text


def flag_unsupported(report, tools_run):
    flags, section = [], ""
    for line in report.splitlines():
        if line.startswith("#"):
            section = line.lower()
            continue
        if "coverage" in section or "follow-up" in section or not line.strip():
            continue
        low = line.lower()
        if re.search(r"skip|not (run|checked|collected|performed|assessed|evaluated)|n/a", low):
            continue
        for tool, pat in TOPICS.items():
            if tool not in tools_run and re.search(pat, low):
                flags.append(f"[{tool} not run] {line.strip()[:160]}")
                break
    return flags


# ---------------------------------------------------------------- reporting
def save_run(name, saved):
    out = ROOT / "evaluation" / "results" / "agent_eval_runs"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.md").write_text(summarize(saved), encoding="utf-8")


def row(label, s):
    tools = ", ".join(t.replace("check_", "").replace("_", " ") for t in s["tools"])
    fb = " **(fell back to rules)**" if s["fell_back"] else ""
    return (f"| {label}{fb} | {len(s['tools'])}: {tools} | {s['facts_matched']}/{s['facts_total']}"
            f" ({s['facts_not_checked']} not checked, {len(s['facts_wrong'])} wrong) | "
            f"{len(s['changes_found'])}/{len(s['changes_found']) + len(s['changes_missed'])}"
            f"{' (missed: ' + ', '.join(s['changes_missed']) + ')' if s['changes_missed'] else ''} | "
            f"{s['sections_present']}/5 | {len(s['flagged_lines'])} | {s['duration_s']} s |")


HEADER = ["| Run | Tools used | Facts correct | Changes found | Report sections | Auto-flagged lines | Time |",
          "|---|---|---|---|---|---|---|"]


def task3(workdir, baseline):
    results = {}
    for kind, request in REQUESTS.items():
        for mode, use_ai in (("checklist", False), ("agent", True)):
            name = f"t3_{kind}_{mode}"
            saved, _ = run_case(workdir, baseline, name, request, use_ai)
            if use_ai and saved["mode"].startswith("Rule-based (AI"):
                print(f"{name}: agent fell back ({saved['mode']}); retrying once")
                saved, _ = run_case(workdir, baseline, name + "_retry", request, use_ai)
            save_run(name, saved)
            results[name] = score(saved, kind)
            print(f"{name}: {results[name]['mode']} | {results[name]['duration_s']} s")
    save_json("agent_vs_checklist.json", results)
    md = ["# Task 3: LLM agent vs fixed checklist", "",
          f"Model: {providers.label(providers.default_provider(), providers.default_model(providers.default_provider()))}. "
          "Target: mock release 2; previous assessment: the same full checklist scan of release 1 for every run.",
          "Time is automated run time only; add analyst review time when the reports are reviewed.", ""]
    for kind, request in REQUESTS.items():
        md += [f"## Request: {request or '(none: standard baseline)'}", "",
               *(["Facts scored: all 19 release-2 facts; changes: the 5 intended."] if kind == "baseline"
                 else ["Facts scored: chatbot detected, chatbot vendor, public pages; changes: chatbot, vendor, pages."]),
               "", *HEADER]
        for mode in ("checklist", "agent"):
            md.append(row(mode, results[f"t3_{kind}_{mode}"]))
        md.append("")
        for mode in ("checklist", "agent"):
            s = results[f"t3_{kind}_{mode}"]
            if s["flagged_lines"] or s["facts_wrong"]:
                md += [f"**{mode}: lines to review**", ""] + [f"- {x}" for x in s["facts_wrong"] + s["flagged_lines"]] + [""]
    md += ["Full reports and decision logs: [`agent_eval_runs/`](agent_eval_runs/)."]
    save_text("agent_vs_checklist.md", "\n".join(md) + "\n")
    return results


def task5(workdir, baseline, n):
    runs = []
    for i in range(1, n + 1):
        name = f"t5_repeat_{i}"
        saved, _ = run_case(workdir, baseline, name, TARGETED, True)
        save_run(name, saved)
        s = score(saved, "targeted")
        s["report_excerpt"] = (saved["report"] or "").splitlines()[:6]
        runs.append(s)
        print(f"{name}: {s['mode']} | {s['duration_s']} s | {', '.join(s['tools'])}")
    valid = [r for r in runs if not r["fell_back"]]
    tool_sets = {tuple(sorted(r["tools"])) for r in valid}
    tool_orders = {tuple(r["tools"]) for r in valid}
    facts_same = len({(r["facts_matched"], tuple(r["facts_wrong"])) for r in valid}) <= 1
    changes_same = len({tuple(r["changes_found"]) for r in valid}) <= 1
    times = [r["duration_s"] for r in valid]
    summary = {"runs": runs, "valid_runs": len(valid), "same_tool_set": len(tool_sets) <= 1,
               "same_tool_order": len(tool_orders) <= 1, "same_facts": facts_same,
               "same_changes": changes_same,
               "time_s": {"min": min(times), "max": max(times), "mean": round(statistics.mean(times), 1)} if times else None}
    save_json("repeatability.json", summary)
    md = ["# Task 5: three repeat runs", "",
          f"Same target (mock release 2), same previous assessment, same request: *{TARGETED}*", "",
          f"- Valid agent runs (no fallback): **{len(valid)}/{n}**",
          f"- Same set of tools every run: **{'yes' if summary['same_tool_set'] else 'no'}**; "
          f"same order: **{'yes' if summary['same_tool_order'] else 'no'}**",
          f"- Same facts every run: **{'yes' if facts_same else 'no'}**; same changes: **{'yes' if changes_same else 'no'}**",
          (f"- Run time: {summary['time_s']['min']}–{summary['time_s']['max']} s "
           f"(mean {summary['time_s']['mean']} s), including free-tier rate-limit waits" if times else ""),
          "", *HEADER]
    md += [row(f"repeat {i}", r) for i, r in enumerate(runs, 1)]
    md += ["", "## First lines of each report (wording comparison)", ""]
    for i, r in enumerate(runs, 1):
        md += [f"**Repeat {i}**", "", *[f"> {l}" for l in r["report_excerpt"] if l.strip()], ""]
    flagged = [(i, x) for i, r in enumerate(runs, 1) for x in r["flagged_lines"] + r["facts_wrong"]]
    if flagged:
        md += ["## Lines to review", ""] + [f"- Repeat {i}: {x}" for i, x in flagged]
    md += ["", "Full reports and decision logs: [`agent_eval_runs/`](agent_eval_runs/)."]
    save_text("repeatability.md", "\n".join(md) + "\n")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["3", "5", "all"], default="all")
    ap.add_argument("--repeats", type=int, default=3)
    args = ap.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    p = providers.default_provider()
    if not providers.is_configured(p):
        raise SystemExit(f"No key for provider {p!r}; add it to .env first.")
    ensure_mock()
    # store.py leaves SQLite connections to the garbage collector, so Windows may still hold a
    # temp database open at exit; ignore that instead of failing after the results are written.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        workdir = Path(tmp)
        baseline = make_baseline(workdir)
        if args.task in ("3", "all"):
            task3(workdir, baseline)
        if args.task in ("5", "all"):
            task5(workdir, baseline, args.repeats)


if __name__ == "__main__":
    main()
