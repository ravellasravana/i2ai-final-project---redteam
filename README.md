# AI Reconnaissance Assistant

An LLM agent that automates the passive reconnaissance phase of a red-team engagement against
**client-approved** bank websites. It writes the analyst report and flags what changed since the
last assessment.

Intro to AI, Fall 2026 · Client project for Jason B., Red Team 27

**Live demo:** <https://redteam27-recon.streamlit.app/> (public demo on a fictional bank site; details in [Setup and demo](#10-setup-and-demo))

**Project board:** [GitHub kanban board](https://github.com/users/ravellasravana/projects/2).

> **Status markers in this report.** ✅ = done, with linked evidence. ⏳ = planned, with the
> measurement method defined but results not yet recorded. Every number below links to the
> script output it came from.

---

## Contents
1. [Problem and business relevance](#1-problem-and-business-relevance)
2. [Scope](#2-scope)
3. [How it works](#3-how-it-works)
4. [Model and agent design](#4-model-and-agent-design)
5. [Tools](#5-tools)
6. [Evaluation](#6-evaluation)
7. [Responsible AI and safeguards](#7-responsible-ai-and-safeguards)
8. [Limitations](#8-limitations)
9. [What's next?](#9-whats-next)
10. [Setup and demo](#10-setup-and-demo)
11. [Repository map](#11-repository-map)
12. [Authors](#12-authors)
13. [References and reused code](#13-references-and-reused-code)

---

## 1. Problem and business relevance

Red Team 27 tests banks and financial institutions for fraud exposure and, more and more, for risks
from customer-facing AI agents. Every engagement starts with the same manual reconnaissance:

- Is the client's site up, and does it serve valid HTTPS?
- Which public pages, forms and login or account-opening flows exist?
- Has the bank added a chatbot or virtual assistant?
- Does it work on mobile? Where is it hosted?
- What changed since the last time we tested?

Analysts repeat this by hand for every client and every re-test. It doesn't scale across clients,
and changes between engagements are easy to miss. A newly added AI assistant or online
account-opening page is exactly what the red team needs to scope next, and exactly what a quick
manual pass can overlook.

**Value to the client:**

| Need | What the assistant does |
|---|---|
| Analyst time on repetitive recon | Runs the standard checks in seconds and drafts the report |
| Consistency across analysts and clients | Same checks, same report structure, every time ([skill + templates](skills/recon-assessment/SKILL.md)) |
| Spotting change between engagements | Stores each assessment and ranks differences by severity (chatbot added = HIGH) |
| Staying inside authorization | Refuses any host not on the approved-target list, in code |

**Success targets** (set in our TP1 scope): **≥ 90% agreement** with a manual analyst's findings and
**≥ 50% time saved**, including the analyst's review of the output. See [Evaluation](#6-evaluation).

**Time per assessment on the mock bank (minutes)**

```mermaid
xychart-beta
    title "Analyst time per assessment (minutes)"
    x-axis ["Manual (measured)", "Checklist + review (est.)", "AI agent + review (est.)"]
    y-axis "Minutes" 0 --> 50
    bar [45.5, 14.5, 15.1]
```

Manual is the analyst's measured average (45 and 46 min). Automated is run time (1.3 s for the
checklist, 34 s for the agent) plus the manual analyst's own 14.5-min review phase as a stand-in,
because review of an automated report hasn't been timed yet ([E6](#6-evaluation)). That is about
67% less analyst time; the client estimates 1–3 h per site today.

![Hosted app flagging a new chatbot on the fictional mock bank](docs/app_changes.png)
*Release 2 of the fictional Steel City Federal: the new Ada chatbot is flagged HIGH,
along with the new account-opening page, the new CSP header and the server upgrade.*

**Challenges:**

- **Cost and speed.** The AI agent depends on a paid or rate-limited model API. On Groq's free
  tier a run took about 34 s versus 1.3 s for the fixed checklist (E4), and production use on
  many clients would need a paid plan or a local model.
- **Adoption and trust.** The agent sometimes reports checks it didn't run as "unchanged"
  (E3, E4, E7), so analysts must still review every report against the evidence. Time savings
  depend on that review staying under about 22 minutes (E6).
- **Data access and authorization.** Every real target needs the client's written approval on file.
  So far only the two client-requested bank sites have been checked, passively (E8). Real sites
  add HTTPS, CDNs, bot protection and JavaScript-loaded chatbots that the mock doesn't have.
- **Third-party data handling.** Only public website data is sent to the model, but some free
  tiers (e.g. Gemini) may use data for training, so the provider must be chosen per client.

## 2. Scope

**In scope:** passive, normal-visitor checks on approved targets:

7 checks (reachability, TLS certificate, HTTP and security headers, public endpoints, chatbot
detection, mobile access, DNS), plus comparison with the previous assessment and a written report.

**Out of scope, on purpose:**

- Logins, form submission, credential testing, fuzzing, port scanning, exploitation.
- Talking to a discovered chatbot (that's active AI red-teaming, a separate phase with separate
  authorization).
- Access tests from Tor, VPN and foreign IPs. The client asked about these, but they need proxy
  infrastructure, and against real bank sites they need explicit written approval per target.
  Analysts do them manually for now, and the report reminds them.

## 3. How it works

```mermaid
flowchart LR
    A["Analyst: approved URL<br/>+ optional request"] --> G{"Scope guardrail<br/>approved_targets.json"}
    G -- off-list --> X["Blocked before any request"]
    G -- approved --> L["LLM agent<br/>Claude or other provider"]
    L -- chooses next tool --> T["Passive recon tools<br/>7 checks"]
    T -- "every call and redirect scope-checked" --> G
    T -- results --> L
    L -- compare_with_previous_scan --> H[("SQLite history")]
    H -- changes ranked by severity --> L
    L --> R["Report: summary, findings,<br/>changes, follow-ups, coverage"]
    R --> V["Analyst review<br/>evidence checklist"]
    R --> H
```

1. The analyst enters an approved URL and, optionally, a request in plain language ("Has the client
   added a chatbot or new account-opening pages?").
2. The guardrail checks the host before anything runs.
3. The LLM agent picks a tool, reads the result and decides the next step. For example, it skips
   TLS on a plain-HTTP site, stops early if the site is down, and checks only the chatbot and pages
   when that's all the analyst asked about.
4. If a previous assessment exists, the agent calls the comparison tool, which returns changes
   ranked high, medium or low.
5. The agent writes the report. The UI streams every decision live, and the run (findings, trace,
   report, changes, model used) is saved for next time.
6. The analyst reviews it against the [evidence checklist](skills/recon-assessment/templates/evidence_review_checklist.md).

Without a model key, a **rule-based mode** runs the same tools as a fixed checklist with a template
report. It works as a fallback, and it's the comparison baseline for evaluation.

## 4. Model and agent design

- **Model used for all recorded results and the hosted demo:** Groq's `openai/gpt-oss-120b`
  through the OpenAI-compatible tool loop (`_run_agent_openai` in [`recon/agent.py`](recon/agent.py)).
  Each saved run records the model actually used.
- **Other supported providers:** Anthropic Claude (`claude-opus-5-5`, through the Messages API with
  tool use, `_run_agent_anthropic`), Google Gemini, xAI and a local Ollama model, all with the same
  tools, system prompt, guardrail and report format. These paths are implemented but weren't
  evaluated to the same extent. Settings: [`recon/providers.py`](recon/providers.py).
- **Manual tool loop, not a framework.** The loop is about 40 lines per provider. Each tool call
  passes through `_run_tool`, which runs the scope check, times the call, logs it to the trace, and
  turns failures into findings instead of crashing.
- **Facts come from code; the model decides and writes.** Tools are ordinary Python returning
  structured data. The model chooses which tools to call and summarizes their output; it doesn't
  produce the findings itself. Report review checks every statement against the raw JSON.
- **System prompt** defines the role (authorized red-team recon), the decision rules, the ban on
  suggesting exploitation, and a fixed five-section report.

**Research influence: Patil et al. (2025), Berkeley Function Calling Leaderboard (BFCL).**
BFCL evaluates how language models call tools, from single calls to stateful, multi-step agentic
tasks, including whether a model correctly abstains from calls it shouldn't make. Its main finding
is that current models handle single tool calls well but still struggle with dynamic
decision-making and long multi-step reasoning. That shaped three design choices:

1. **Short, well-described tool loop.** Because single tool calls are a model's strength and long
   reasoning chains its weakness, each assessment is one target and at most 8 tools, and every
   tool has a strict schema and a description stating purpose, input, output and limits
   ([tool_registration.md](evaluation/results/tool_registration.md)). Facts come from code, not
   the model.
2. **Abstention is part of the task.** BFCL treats not calling a tool as a skill. Our system prompt
   gives the agent explicit rules for skipping checks (no TLS on a plain-HTTP site, stop if the
   site is down, only the relevant checks for a narrow question), and E3 records which tools it
   chose and skipped.
3. **Tool choice and the final answer are scored separately.** Following BFCL, which checks the
   calls themselves rather than only the final output, we scored the agent's tool selection (E3,
   E4) separately from whether its report was supported by evidence. That split exposed our main
   weakness: the agent chose sensible tools but sometimes wrote "unchanged" for checks it never
   ran, so the fixed checklist stays as the trusted baseline and every report gets an evidence
   review.

## 5. Tools

8 custom tools are registered with the model. Each description states its purpose, input, output
and constraints, because that text is what the model uses to decide when to call it.
Full reference: [`docs/tools.md`](docs/tools.md).

| Tool | Gathers | Traffic |
|---|---|---|
| `check_accessibility` | Reachability, status, response time, redirect chain, HTTPS landing | 1 page load |
| `check_tls_certificate` | Issuer, validity, days to expiry, TLS version, SANs | 1 TLS handshake |
| `inspect_http_headers` | Server banner, CDN/WAF, cookies, 6 standard security headers | 1 page load |
| `discover_public_endpoints` | Homepage links, robots.txt, sitemap.xml, 10 common public paths, forms | About 13 requests, 0.1 s apart |
| `detect_chatbot` | 29 chatbot/virtual-assistant vendor signatures plus generic hints on 4 pages | 4 page loads |
| `check_mobile_access` | Desktop vs mobile: blocking, mobile redirects, viewport, app links | 2 page loads |
| `dns_lookup` | IPv4/IPv6, reverse DNS | DNS only |
| `compare_with_previous_scan` | Changes vs the last assessment, ranked by severity | none |

✅ Registration and execution verified: [`evaluation/results/tool_registration.md`](evaluation/results/tool_registration.md)
(8 tools, all with strict schemas and complete descriptions, all executed through the agent's tool path).

**Reusable assessment skill and templates**
The [`recon-assessment` skill](skills/recon-assessment/SKILL.md) packages the workflow for an analyst to reuse. It explains how to confirm target authorization, submit an assessment request, inspect tool results, review evidence and prepare the report. Its templates cover [analyst requests](skills/recon-assessment/templates/analyst_requests.md), [target authorization](skills/recon-assessment/templates/target_authorization.md), [report structure](skills/recon-assessment/templates/report_template.md) and [evidence review](skills/recon-assessment/templates/evidence_review_checklist.md).

The manual and automated report formats use the same five main sections so their outputs can be compared. The skill is designed to support repeat assessments and future client use. Its presence does not establish that every saved report has completed analyst sign-off; outstanding review items are identified in the evaluation limitations.

## 6. Evaluation

| # | Question | Method | Result |
|---|---|---|---|
| E1 | Does the mock bank produce the intended findings? | Expected values written from the mock's source; all tools run on releases 1 and 2 ([`verify_mock.py`](evaluation/verify_mock.py)) | ✅ **38/38 facts matched**; change detection found exactly the 5 intended changes ([results](evaluation/results/mock_verification.md)) |
| E2 | Does the guardrail stop unauthorized requests? | 8 requested tool calls replayed with and without the guardrail on a simulated network ([`guardrail_comparison.py`](evaluation/guardrail_comparison.py)) | ✅ Off-list hosts reached: **0/8 with, 4/8 without** ([results](evaluation/results/guardrail_comparison.md)) |
| E3 | Does the model really choose tools? | Recorded live agent runs on mock releases 1 and 2 (Groq `openai/gpt-oss-120b`), exported with [`export_runs.py`](evaluation/export_runs.py) | ✅ Baseline: model chose 5 of 8 tools, skipped TLS (no HTTPS) and DNS ([run 1](evaluation/demo/run_1.md)). Chatbot question: 4 tools incl. comparison; flagged Ada chatbot (HIGH) and `/open-account` ([run 2](evaluation/demo/run_2.md)). Run 2's report also made one **unsupported claim** ("headers unchanged", but headers weren't checked). [Screen recording](evaluation/demo/agent_mode_demo.mp4) |
| E4 | LLM agent vs fixed checklist | Same request, same release (2), same previous assessment, both modes ([`agent_eval.py --task 3`](evaluation/agent_eval.py)) | ✅ Standard request: checklist 19/19 facts, 5/5 changes in 1.3 s; agent chose 6 tools, 17/19 (skipped DNS and TLS), 5/5 changes in 34 s. Chatbot question: both 3/3 facts, 3/3 changes. **The agent wrote 1 unsupported claim per report; the checklist wrote none** ([results](evaluation/results/agent_vs_checklist.md)). Analyst review time ⏳ |
| E5 | Accuracy vs a manual analyst | Unit = one fact from the [38-fact sheet](evaluation/manual_baseline/findings_template.csv); agreement = matching facts ÷ facts checked. Manual baseline by one analyst, both releases ([`manual_baseline/`](evaluation/manual_baseline/)); [`task4_accuracy_time.py`](evaluation/task4_accuracy_time.py) | ✅ Target ≥ 90% met. **Checklist vs manual: 38/38 (100%).** **Agent vs manual: 17/17 facts it checked (100%)**, 0 wrong, but it skipped 2 of 19 (coverage 89%). Both found the same 5 changes; the analyst added 3 observations and rated the new account page HIGH (tool: MEDIUM). Manual baseline vs expected: 38/38 ([results](evaluation/results/accuracy_time.md)) |
| E6 | Time saved | Manual time (inspect + write + review, [protocol](evaluation/manual_baseline/PROTOCOL.md)) vs automated run + analyst review and corrections | ✅ **Estimated** (target ≥ 50%). Manual: **45 and 46 min** per release. Automated run: 1.3 s (checklist), 34 s (agent). Using the analyst's own review phase (14.5 min) as the review time: **~67% saved** vs the baseline, **75–92%** vs the client's estimate of **1–3 h per site** (Jason, email 2026-11-30). The 50% target holds if review and corrections take under **~22 min**. Timing an analyst's review of an automated report is listed under What's next ([results](evaluation/results/accuracy_time.md)) |
| E7 | Repeatability | Chatbot question 3 times, same release and previous assessment ([`agent_eval.py --task 5`](evaluation/agent_eval.py)) | ✅ Same facts and changes in 3/3 runs; same 5 tools each time (order differed once); wording varied but led with the same findings; 8–63 s (rate-limit waits). 2 of 3 reports claimed mobile and DNS were "unchanged" without checking them ([results](evaluation/results/repeatability.md)) |
| E8 | Does it work on the client's real bank sites? | The 2 client-requested sites (Somerset Trust, Wintrust), all 7 passive checks 3 times each in checklist mode; 8 facts re-measured with a separate minimal implementation; chatbot checked in a real browser ([`real_site_validation.py`](evaluation/real_site_validation.py)) | ✅ **19/19 facts identical across 3 runs** on both sites; **8/8 cross-checked facts agree** on both. Chatbot: Glia found on Somerset Trust and confirmed in the browser; none on Wintrust, also confirmed. Found and fixed one miss: Wintrust's Fastly CDN wasn't recognized (it only shows an `X-Served-By: cache-…` header). Wintrust's IP address rotates between Fastly edges ([results](evaluation/results/real_site_validation.md)) |

**Agent vs checklist in one line (E4, E7).** On this target the agent's facts were as accurate as the
checklist's and stable across runs, and it adapted its tool choice to the question. But it was slower
on the free tier, and it is the only source of unsupported claims: it fills in "unchanged" for checks
it didn't run, using the previous scan. That's why every report goes through the evidence review, and
why the checklist stays as the trusted baseline. Unsupported-claim counts are auto-flagged by keyword
and should be confirmed by a reviewer.

**How far E5 and E6 go.** The manual baseline is **AI-assisted**: the analyst used ChatGPT for
guidance, interpretation, severity and drafting (disclosed in the reports), so it isn't fully
independent, and its 45–46 min is likely faster than an unassisted analyst. That makes the time
savings conservative. There was one analyst, phase times are self-reported, and the target is the
mock bank. The time saving is an estimate until someone times the review of an automated report.

**What E1 and E2 show, and what they don't.** E1 shows the tools and the mock agree with the mock's
design; it isn't accuracy on real bank sites. E2 also found a real gap: before the fix, an approved
site that **redirected** to another domain made the tools contact that domain (scenario G5, with
the guardrail on). Redirects are now scope-checked hop by hop. Details: [`docs/guardrails.md`](docs/guardrails.md).

Reproduce E1, E2 and the tool check:
```powershell
.venv\Scripts\python.exe -m evaluation.verify_mock
.venv\Scripts\python.exe -m evaluation.task4_accuracy_time      # E5 + E6
.venv\Scripts\python.exe -m evaluation.guardrail_comparison
.venv\Scripts\python.exe -m evaluation.check_tools
.venv\Scripts\python.exe -m evaluation.test_openai_loop
.venv\Scripts\python.exe -m evaluation.real_site_validation    # E8; passive checks on the 2 client sites
.venv\Scripts\python.exe -m evaluation.agent_eval --task all   # E4 + E7; needs a model key, several minutes on free tiers
```

## 7. Responsible AI and safeguards

| Risk | Safeguard |
|---|---|
| Scanning a site without permission | Approved-target list enforced in code before every tool call and on every redirect hop; hosts can only be added with an authorization reference and a confirmation box ([`recon/scope.py`](recon/scope.py), [authorization form](skills/recon-assessment/templates/target_authorization.md)) |
| The model asks for an off-list target | The call is refused (`OUT_OF_SCOPE`), logged in the trace, and nothing is sent. The prompt can't widen scope; only the authorization form can |
| Causing load or harm on client sites | Passive checks only: normal page loads, fixed short path list, 0.1 s spacing, no logins, forms, fuzzing or port scans |
| Hallucinated findings | Facts come from tool output; reports go through an evidence review that traces each statement to raw JSON and counts unsupported claims |
| Overconfident negatives | Reports say "not detected" rather than "not present" for chatbots and pages (static-HTML and fixed-list limits) |
| Transparency about the model | Every saved run records the provider and model; provider failures fall back to rule-based mode and are labeled that way |
| Client data sent to third-party models | Only public website data is sent. Gemini's free tier may use data for training; we note this before using it on real client sites. The Ollama option keeps everything local |

Approval of real targets: the two client bank hosts on the list were requested and approved by the client on
2026-11-02. On 2026-12-02 they were checked for validation (E8): passive, normal-visitor requests
only (about 15 page loads per run, 0.1 s apart), checklist mode, so no site data went to a model.
E1–E7 ran on the mock bank only.

Naming: on 2026-11-30 Jason confirmed by email that the project may name Red Team 27 and the two
client banks (in this repo and on the poster). This covers naming only, not running checks on those sites.

**Simulated data and quality checks**

Development and evaluation use Steel City Federal, a fictional bank served by [`mock_site/server.py`](mock_site/server.py). Release 1 provides the baseline site. Release 2 adds an account-opening page and an Ada chatbot integration, introduces a Content Security Policy header and changes the advertised server version. Other properties remain stable so the comparison can also reveal false change reports.

Expected findings were defined by reading the mock server implementation and recorded in [`evaluation/expected_findings.json`](evaluation/expected_findings.json). The verification script compares tool observations with those expected values across both releases and checks the intended release differences. The saved verification matched 38/38 expected facts and all five expected change entries. This verifies consistency with the mock design. The separate comparison with Ahmed’s AI-assisted manual baseline is reported in E5.

The mock provides controlled, reproducible scenarios without customer records. It has simple static HTML and no HTTPS service or CDN/WAF, so these results do not establish accuracy on real bank websites. The simulated target includes an external chatbot script reference; the tests establish detection of that integration, while full chatbot functionality remains unverified. See [mock-data design and limitations](docs/mock_data.md).


## 8. Limitations

- **Static HTML only.** Chatbots injected later by JavaScript or tag managers can be missed.
- **Fixed path list.** Pages that aren't linked, in the sitemap or on the 10-path list aren't found.
- **Breadth of approval.** Approving a domain also approves its subdomains and every port; DNS isn't
  pinned ([`docs/guardrails.md`](docs/guardrails.md)).
- **Mock target is a best case.** No HTTPS, CDN or bot protection, and clean markup
  ([`docs/mock_data.md`](docs/mock_data.md)). On real sites we've checked 2 banks for consistency
  and cross-checked facts (E8), not a full manual comparison like E5.
- **No Tor/VPN/geo-IP access testing**, and therefore no "region now blocked" change detection.
- **Model variability.** Tool choice and report wording can differ between runs and providers
  (measured in E7).
- **Single-user prototype.** Local SQLite history, no authentication, no scheduling.

## 9. What's next?

- Tor / VPN / foreign-IP access checks through a proxy pool, with per-target written approval, so
  change detection can flag a region that's now blocked.
- Render pages in a headless browser to catch JavaScript-injected chatbots.
- Scheduled re-scans with alerts on high-severity changes (new chatbot, HTTPS lost, new forms).
- Tighter scope model: explicit subdomain and port approval, expected IP ranges, a second approver.
- More mock releases: an HTTPS variant, a removed page, a JavaScript-loaded chatbot.
- Report export in the format Red Team 27 uses (PDF or Word).
- Time an analyst reviewing and correcting an automated report, so the E6 time saving becomes a measurement instead of an estimate.

**Open concerns:** see [Limitations](#8-limitations) and the Challenges in [section 1](#1-problem-and-business-relevance).

## 10. Setup and demo

**Windows, Python 3.12:**
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python.exe -m streamlit run app.py
```
Then click **Start mock bank site** in the sidebar. `run_demo.bat` does the same using the `python`
on your PATH.

**macOS / Linux, Python 3.12:**
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -m streamlit run app.py
```
The evaluation commands in section 6 use Windows paths. On macOS/Linux, activate the venv and
replace `.venv\Scripts\python.exe` with `python`.

**Reproducing the recorded agent configuration**
For the Groq configuration used in the saved evaluation, edit the local `.env` file after copying `.env.example`:

```dotenv
RECON_PROVIDER=groq
RECON_MODEL=openai/gpt-oss-120b
GROQ_API_KEY=your_own_key
```
**Choosing the model.** Pick a provider in the sidebar (*Model provider*) or set `RECON_PROVIDER` in
`.env`, and add that provider's key. Without a key, the app uses rule-based mode.

| Provider | Key in `.env` | Default model | Notes |
|---|---|---|---|
| Claude (Anthropic) | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | Code default if `RECON_PROVIDER` isn't set; adaptive thinking. Not used in the recorded results |
| Groq | `GROQ_API_KEY` | `openai/gpt-oss-120b` | **Used for all recorded results and the hosted demo.** Free tier; rate limits add waits (a full run took about 34 s) |
| Google Gemini | `GEMINI_API_KEY` | `gemini-2.5-flash` | Free tier; free-tier data may be used by Google |
| xAI Grok | `XAI_API_KEY` | `grok-4` | Paid |
| Local (Ollama) | none | `qwen2.5:7b` | Offline; about 1–3 min per assessment on a laptop CPU |

Model names change over time. If one is rejected, type a current name in the sidebar's *Model* box.

**Hosted app:** ✅ **<https://redteam27-recon.streamlit.app/>** (first live run 2026-11-30: AI agent mode on
Groq, 6 checks in 26.7 s). Deployed on Streamlit Community Cloud from `main` (`app.py`),
in **public-demo mode** (`RECON_HOSTED=1`):
- The fictional mock bank starts inside the app (a background thread), so no second service is needed.
- Scope is **locked** to the mock bank and `example.com`. The client list in `data/approved_targets.json`
  isn't used, and targets can't be added from the UI, since anyone with the link can use it.
- The model key and settings are in the app's **Secrets** (never in the repo):
  ```toml
  RECON_HOSTED = "1"
  RECON_PROVIDER = "groq"
  GROQ_API_KEY = "..."
  ```
- History is shared by visitors and resets when the app restarts or sleeps.

Test the same mode locally: `$env:RECON_HOSTED = "1"; .venv\Scripts\python.exe -m streamlit run app.py`.

**Backup demo video:** [`evaluation/demo/agent_mode_demo.mp4`](evaluation/demo/agent_mode_demo.mp4)
(3.5 min, no audio; baseline → site update with change detection → guardrail block → history).

**Demo (about 5 minutes).** The full talk track is in [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md).
1. **Baseline:** mock release 1 → *Run reconnaissance* on `http://localhost:8765`. Show the live log,
   metrics, report and raw JSON.
2. **The client changes their site:** switch *Website release* to 2 and run again. The changes table
   flags the chatbot (HIGH), `/open-account`, the new CSP header and the server upgrade.
3. **Guardrail:** enter `https://google.com`. It's blocked before any request.
4. **Real site:** `https://example.com` shows live TLS and DNS results.
5. **Agent mode:** ask *"Has the client added a chatbot or new account-opening pages?"* and show the
   model picking only the relevant tools.

## 11. Repository map

```
app.py                         Streamlit UI
recon/agent.py                 Agent loops (Claude / OpenAI-compatible), rule-based fallback, report template
recon/providers.py             Model provider settings
recon/tools.py                 7 passive recon tools; scope-checked redirect handling
recon/scope.py                 Approved-target guardrail
recon/store.py                 SQLite history and change detection
mock_site/server.py            Fictional bank "Steel City Federal", releases 1 and 2
data/approved_targets.json     Approved-target list
skills/recon-assessment/       Analyst skill: SKILL.md + report, evidence-review, request and authorization templates
docs/                          tools.md, guardrails.md, mock_data.md
evaluation/                    Evaluation scripts, expected findings, manual-baseline protocol
evaluation/results/            Saved outputs (evidence for section 6)
DEMO_SCRIPT.md                 Client demo talk track
```
**Project coordination**
The team uses the [GitHub kanban board](https://github.com/users/ravellasravana/projects/2) to track work through To Do, In Progress and Done. Cards cover requirements gathering, implementation, evaluation, documentation and presentation preparation. The board’s task records and linked evidence support the project history.

## 12. Authors

| Name | GitHub | Role | Bio |
|---|---|---|---|
| Sravana Ravella | [@ravellasravana](https://github.com/ravellasravana) | Technical Lead and Developer | Sravana led the technical design and development of the AI-assisted reconnaissance prototype. Sravana implemented the application’s tool-based workflow and supported its integration, testing, and deployment. |
| Chau Vu | [@chv14](https://github.com/chv14) | Project Planning and Documentation | Chau coordinated project planning and prepared written deliverables. Chau also maintained the README and GitHub kanban board to keep documentation and task tracking current. |
| Jonathan Wang | [@wangjona9](https://github.com/wangjona9) | Poster Design and Client Communication | Jonathan designed the project poster and supported communication with the client. Jonathan’s contributions helped present the project’s purpose, approach, and results clearly. |
| Derek Chi | [@nivider777](https://github.com/nivider777) | Client Communication and Presentation Coordination | Derek supported client communication and coordinated presentation logistics. Derek helped prepare the team to explain the project and demonstrate its work at the final session. |
| Ahmed Elabd | [@lol248](https://github.com/lol248) | Technical Support and Evaluation | Ahmed provided technical support and completed the manual baseline assessment for both mock-bank releases. Ahmed documented findings, supporting evidence, reports, and timing information for evaluating the prototype’s accuracy and efficiency. |

Client: Jason B., Red Team 27.

## 13. References and reused code

**Research paper**

Patil, S. G., Mao, H., Yan, F., Ji, C. C.-J., Suresh, V., Stoica, I., & Gonzalez, J. E. (2025). The Berkeley Function Calling Leaderboard (BFCL): From tool use to agentic evaluation of large language models. In *Proceedings of the 42nd International Conference on Machine Learning* (Vol. 267, pp. 48371–48392). PMLR. https://proceedings.mlr.press/v267/patil25a.html

**Standards and documentation**
- MITRE. (n.d.). *Reconnaissance, tactic TA0043*. MITRE ATT&CK. https://attack.mitre.org/tactics/TA0043/
- OWASP Foundation. (n.d.). *OWASP Secure Headers Project*. https://owasp.org/www-project-secure-headers/
- Anthropic. (n.d.). *Tool use with Claude*. https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview
- Groq. (n.d.). *OpenAI compatibility*. https://console.groq.com/docs/openai
- Google. (n.d.). *OpenAI compatibility*. Gemini API documentation. https://ai.google.dev/gemini-api/docs/openai
- xAI. (n.d.). *REST API reference*. https://docs.x.ai/developers/rest-api-reference
- Ollama. (n.d.). *OpenAI compatibility*. https://docs.ollama.com/api/openai-compatibility
- Streamlit. (n.d.). *Prep and deploy your app on Community Cloud*. https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app

**Software dependencies:**
- Streamlit. (n.d.). *Streamlit documentation*. https://docs.streamlit.io/
- Requests contributors. (n.d.). *Requests documentation*. https://requests.readthedocs.io/en/latest/
- pandas development team. (n.d.). *pandas documentation*. https://pandas.pydata.org/docs/
- python-dotenv contributors. (n.d.). *python-dotenv documentation*. https://bbc2.github.io/python-dotenv/
- Anthropic. (n.d.). *Anthropic Python API library*. GitHub. https://github.com/anthropics/anthropic-sdk-python
- Certifi contributors. (n.d.). *Certifi Python package*. GitHub. https://github.com/certifi/python-certifi

The documentation and software sources above were accessed on December 2, 2026. Package requirements are listed in [`requirements.txt`](requirements.txt).

**Reused code and AI assistance.** No third-party source code is copied into this repository
beyond the libraries above. Parts of the evaluation scripts, documentation and the provider-switching
code were written with the help of Claude Code (Anthropic) and reviewed by the team.
