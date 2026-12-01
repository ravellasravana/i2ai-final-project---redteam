"""Task 4: accuracy and time savings of the automated assessment vs the manual baseline.

Accuracy (E5): the unit is one fact from the 38-fact sheet (19 facts x 2 releases).
  - The manual baseline (evaluation/manual_baseline/findings_template.csv) is parsed and normalized.
  - Checklist mode: every tool runs live on mock releases 1 and 2 and each fact is compared with the
    manual value. Agreement = matching facts / facts checked.
  - AI agent mode: taken from the Task 3 run on release 2 (evaluation/results/agent_vs_checklist.json),
    which scored the agent against expected_findings.json. Where the manual value equals the expected
    value (checked here), agreement with the manual baseline is the same.

Time (E6): manual time per release comes from manual_baseline/timing.csv (inspection + writing +
review). Automated time = run time (Task 3) + analyst review and corrections. Review of an automated
report has NOT been timed yet, so the script reports the break-even review time for the >=50% target
and estimates using the manual analyst's own review phase as a stand-in. The client's estimate for a
real-site manual recon (1-3 h, email 2026-11-30) is shown as a second reference.

Run:  .venv\\Scripts\\python.exe -m evaluation.task4_accuracy_time
"""
import csv
import json

from .common import RESULTS, ROOT, ensure_mock, mock_release, save_json, save_text
from .verify_mock import EXPECTED, extract_facts, run_all_tools

BASE = ROOT / "evaluation" / "manual_baseline"
TARGET_AGREEMENT = 0.90
TARGET_SAVED = 0.50
CLIENT_MANUAL_MIN = (60, 180)  # Jason B., email 2026-11-30


def _list(value):
    if value.strip().lower() in ("", "none", "none detected", "not detected", "false"):
        return []
    return sorted(v.strip() for v in value.split(";") if v.strip())


def _bool(value):
    return value.strip().lower() in ("true", "yes", "1")


def normalize(fact, value):
    """Manual sheet text -> the same shape extract_facts() produces."""
    v = value.strip()
    if fact == "status_code":
        return int(v)
    if fact in ("reachable", "uses_https", "https_available", "chatbot_detected", "mobile_accessible",
                "mobile_optimized", "separate_mobile_site"):
        return _bool(v)
    if fact == "security_headers_present":
        return sorted(h.lower() for h in _list(v))
    if fact == "cdn_or_waf":
        return None if v.lower() in ("", "none", "not detected") else v
    if fact == "forms_on_homepage":
        return [] if v.lower() in ("false", "none", "") else _list(v)
    if fact in ("robots_disallow", "all_public_paths", "common_paths_found", "chatbot_vendors", "ipv4"):
        return _list(v)
    return v  # server


def comparable(fact, value):
    """Facts the manual sheet records in a coarser form are compared at that level."""
    if fact in ("cookies_set", "app_store_links"):
        return bool(value) and value not in ("false", "False")
    return value


def load_manual():
    rows = list(csv.DictReader((BASE / "findings_template.csv").open(encoding="utf-8")))
    manual = {"1": {}, "2": {}}
    for r in rows:
        f = r["fact"]
        raw = r["observed_value"]
        manual[r["release"]][f] = _bool(raw) if f in ("cookies_set",) else (
            raw.strip() if f == "app_store_links" else normalize(f, raw))
    return manual


def load_timing():
    rows = list(csv.DictReader((BASE / "timing.csv").open(encoding="utf-8")))
    return [{k: (float(v) if k.endswith("_min") else v) for k, v in r.items()} for r in rows]


def compare(manual, auto):
    out = []
    for fact, m in manual.items():
        a = auto.get(fact)
        out.append({"fact": fact, "manual": m, "automated": a,
                    "agree": comparable(fact, m) == comparable(fact, a)})
    return out


def main():
    manual = load_manual()

    # Manual vs ground truth (how independent/valid the baseline is)
    vs_expected = {rel: compare(manual[rel], {k: (sorted(v) if isinstance(v, list) else v)
                                              for k, v in EXPECTED["releases"][rel]["facts"].items()})
                   for rel in ("1", "2")}
    manual_ok = sum(r["agree"] for rows in vs_expected.values() for r in rows)
    manual_n = sum(len(rows) for rows in vs_expected.values())

    # Checklist mode, live, vs manual
    ensure_mock()
    checklist = {}
    for rel in ("1", "2"):
        with mock_release(int(rel)):
            checklist[rel] = compare(manual[rel], extract_facts(run_all_tools()))
    chk_ok = sum(r["agree"] for rows in checklist.values() for r in rows)
    chk_n = sum(len(rows) for rows in checklist.values())

    # Agent mode (Task 3, release 2)
    t3 = json.loads((RESULTS / "agent_vs_checklist.json").read_text(encoding="utf-8"))
    ag = t3["t3_baseline_agent"]
    manual_r2_is_expected = all(r["agree"] for r in vs_expected["2"])
    ag_checked = ag["facts_total"] - ag["facts_not_checked"]
    ag_agree = ag["facts_matched"] if manual_r2_is_expected else None

    # Time
    timing = load_timing()
    manual_min = sum(t["total_min"] for t in timing) / len(timing)
    review_min = sum(t["review_min"] for t in timing) / len(timing)
    runs = {"checklist": t3["t3_baseline_checklist"]["duration_s"] / 60, "agent": ag["duration_s"] / 60}

    def saved(manual_total, run_min, review):
        return 1 - (run_min + review) / manual_total

    time_rows = []
    for mode, run_min in runs.items():
        time_rows.append({
            "mode": mode, "run_s": round(run_min * 60, 1), "run_min": round(run_min, 2),
            "break_even_review_min": round(manual_min * (1 - TARGET_SAVED) - run_min, 1),
            "saved_vs_baseline_est": round(saved(manual_min, run_min, review_min), 3),
            "saved_vs_client_est": [round(saved(m, run_min, review_min), 3) for m in CLIENT_MANUAL_MIN],
        })

    result = {
        "manual_vs_expected": {"agree": manual_ok, "total": manual_n},
        "checklist_vs_manual": {"agree": chk_ok, "total": chk_n, "rate": chk_ok / chk_n,
                                "disagreements": [dict(r, release=rel) for rel, rows in checklist.items()
                                                  for r in rows if not r["agree"]]},
        "agent_vs_manual_r2": {"agree": ag_agree, "checked": ag_checked, "total": ag["facts_total"],
                               "wrong": ag["facts_wrong"], "rate_of_checked":
                                   (ag_agree / ag_checked) if ag_agree is not None else None},
        "timing": {"manual_runs": timing, "manual_mean_min": manual_min, "manual_review_mean_min": review_min,
                   "client_manual_min": CLIENT_MANUAL_MIN, "automated": time_rows},
        "caveats": [
            "The manual baseline is AI-assisted (ChatGPT guidance, interpretation, severity and drafting), "
            "disclosed in the reports; one analyst; self-reported phase times.",
            "Review and correction of the automated report has not been timed; estimates use the manual "
            "analyst's own review phase as a stand-in.",
            "Mock bank only, not the client's real sites.",
        ],
        "details": {"manual_vs_expected": vs_expected, "checklist_vs_manual": checklist},
    }
    save_json("accuracy_time.json", result)

    pct = lambda x: f"{x * 100:.0f}%"  # noqa: E731
    md = [
        "# Task 4: accuracy and time savings", "",
        "Unit of agreement: one fact from the 38-fact sheet (19 facts x mock releases 1 and 2). "
        "Manual reference: [`manual_baseline/`](../manual_baseline/) (Ahmed, 2026-11-30).", "",
        "## Accuracy (E5, target >= 90%)", "",
        "| Comparison | Agreement | Target met |", "|---|---|---|",
        f"| Manual baseline vs expected values (validity check) | {manual_ok}/{manual_n} | - |",
        f"| **Checklist mode vs manual** (live, both releases) | **{chk_ok}/{chk_n} ({pct(chk_ok / chk_n)})** | "
        f"{'yes' if chk_ok / chk_n >= TARGET_AGREEMENT else 'no'} |",
    ]
    if ag_agree is not None:
        md.append(f"| **AI agent vs manual** (release 2, Task 3 run) | **{ag_agree}/{ag_checked} facts it checked "
                  f"({pct(ag_agree / ag_checked)})**; {ag['facts_not_checked']} of {ag['facts_total']} not checked "
                  f"(skipped DNS, TLS); 0 wrong | {'yes' if ag_agree / ag_checked >= TARGET_AGREEMENT else 'no'} "
                  f"(coverage {pct(ag_agree / ag['facts_total'])}) |")
    if result["checklist_vs_manual"]["disagreements"]:
        md += ["", "Disagreements:", ""] + [f"- R{d['release']} `{d['fact']}`: manual {d['manual']!r}, "
                                            f"automated {d['automated']!r}"
                                            for d in result["checklist_vs_manual"]["disagreements"]]
    md += [
        "", "Both sides also found the same 5 intended changes between releases (manual: "
        "`report_release2.md`; automated: Task 3). The manual analyst added 3 extra observations "
        "(CSP blocking chatbot requests, response time, common-path count) and rated the new "
        "account page HIGH where the tool rates new pages MEDIUM.", "",
        "## Time (E6, target >= 50% saved)", "",
        "| Run | Inspection | Writing | Review | Total |", "|---|---|---|---|---|",
    ]
    md += [f"| Manual, release {t['release']} ({t['first_or_repeat']}) | {t['inspection_min']:.0f} min | "
           f"{t['report_writing_min']:.0f} min | {t['review_min']:.0f} min | **{t['total_min']:.0f} min** |"
           for t in timing]
    md += [
        "", f"Automated = run time + analyst review and corrections. Review of an automated report "
        f"**hasn't been timed yet**, so the estimate uses the manual analyst's own review phase "
        f"({review_min:.1f} min) as a stand-in.", "",
        "| Mode | Run time | Break-even review time for 50% | Est. saved vs manual baseline "
        f"({manual_min:.1f} min) | Est. saved vs client's 1-3 h |", "|---|---|---|---|---|",
    ]
    md += [f"| {r['mode']} | {r['run_s']} s | {r['break_even_review_min']} min | "
           f"**{pct(r['saved_vs_baseline_est'])}** | {pct(r['saved_vs_client_est'][0])}-"
           f"{pct(r['saved_vs_client_est'][1])} |" for r in time_rows]
    md += ["", "Reading it: the 50% target holds as long as an analyst can review and correct the "
           f"automated report in under about {time_rows[1]['break_even_review_min']:.0f} minutes.", "",
           "## Caveats", ""] + [f"- {c}" for c in result["caveats"]]
    save_text("accuracy_time.md", "\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
