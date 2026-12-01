# Manual baseline protocol

Task 2. A team member inspects each mock release **by hand**, records what they find and times the
work. This is the reference that the automated runs (Tasks 3 to 5) are compared against.

**Status: done (2026-11-30, Ahmed Elabd), as an AI-assisted manual baseline:** ChatGPT gave
guidance, interpretation, severity and drafting help (disclosed in both reports). Results and the
comparison with the automated runs are in
[`../results/accuracy_time.md`](../results/accuracy_time.md). Expected values are in
[`../expected_findings.json`](../expected_findings.json), but **don't look at them while doing the
manual run**, or the baseline is no longer independent.

## Test conditions (record these in `timing.csv`)

- Target: `http://localhost:8765`, release 1, then release 2. Switch with the app sidebar *Website
  release* control, or write `1`/`2` to `data/mock_version.txt`.
- Start the mock: `.venv\Scripts\python.exe mock_site\server.py`
- Tools allowed: a desktop browser (Chrome or Edge) with DevTools, plus PowerShell.
- Record the date, person, machine, browser version and whether this is their first or a repeat
  inspection.
- One person, one sitting per release, no automated recon tool.

## The agreed checks

Use the same checks as the tool, so results can be compared fact by fact. Each row in
`findings_template.csv` is one fact, which is the **unit of agreement** for Task 4.

| # | Check | How to do it manually | Facts to record |
|---|---|---|---|
| 1 | Accessibility | Open the URL; DevTools → Network → first document request | reachable, status_code, uses_https |
| 2 | HTTPS / TLS | Try `https://localhost:8765` | https_available |
| 3 | HTTP headers | DevTools → Network → document → Response headers | server, security_headers_present (of the 6: HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy), cookies_set, cdn_or_waf |
| 4 | Public endpoints | Read the nav/footer links; open `/robots.txt` and `/sitemap.xml`; try `/login /signin /open-account /support /contact /help /careers /privacy /.well-known/security.txt /api` | robots_disallow, all_public_paths, common_paths_found, forms_on_homepage |
| 5 | Chatbot | Look at the page; View Source on `/`, `/support`, `/help`, `/contact` and search for chat/assistant scripts | chatbot_detected, chatbot_vendors |
| 6 | Mobile | DevTools device toolbar (iPhone), reload | mobile_accessible, mobile_optimized (viewport meta), separate_mobile_site, app_store_links |
| 7 | DNS | `Resolve-DnsName localhost` | ipv4 |
| 8 | Changes | After release 2, list everything that differs from release 1 and rate it high/medium/low | change list |

## Timing

Time from opening the browser **to a finished, reviewed analyst report**, including:

1. inspection (checks 1 to 7),
2. writing the report with the same five sections as the app (Executive summary, Findings,
   Changes since last assessment, Suggested analyst follow-ups, Coverage); use
   [`../../skills/recon-assessment/templates/report_template.md`](../../skills/recon-assessment/templates/report_template.md),
3. a review pass (re-read and correct).

Record each phase separately in `timing.csv`, because Task 4 compares time "including corrections
and analyst review".

## Evidence

Save screenshots to `evaluation/manual_baseline/evidence/` as `r<release>_<check>.png` (e.g.
`r2_chatbot.png`), and the finished reports as `report_release1.md` and `report_release2.md`.
Reference the file names in the `evidence` column.
