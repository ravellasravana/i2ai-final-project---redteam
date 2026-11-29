# AI Reconnaissance Assistant (prototype)

Intro to AI, client project for Jason B. (Red Team 27).

Red-team engagements start with the same reconnaissance every time: is the client's site up, what does
HTTPS look like, which public pages exist, is there a chatbot, can you reach it on mobile. This prototype
automates that **passive** phase for **client-approved** targets, writes the report, and highlights what
changed since the last assessment.

## Run it

```
pip install -r requirements.txt
copy .env.example .env        (optional: add a model API key to enable AI agent mode)
streamlit run app.py
```
Or double-click `run_demo.bat`. Then start the mock bank site from the sidebar.

Without an API key, the app runs in **rule-based mode**: the same tools run as a fixed checklist with a
template report. With a key, **AI agent mode** turns on.

### Choosing the model

The agent's model is switchable in the sidebar (*Model provider*), or with `RECON_PROVIDER` in `.env`.
Tools, guardrail, system prompt and report format are the same for every provider. Every saved
assessment records the provider and model it ran on, in the History tab and the trace.

| Provider | Key in `.env` | Default model | Notes |
|---|---|---|---|
| Claude (Anthropic) | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | Anthropic Messages API with adaptive thinking |
| Groq | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | Free tier with rate limits; fast |
| Google Gemini | `GEMINI_API_KEY` | `gemini-2.5-flash` | Free tier; free-tier data may be used by Google |
| xAI Grok | `XAI_API_KEY` | `grok-4` | Paid |
| Local (Ollama) | none | `qwen2.5:7b` | Runs offline; about 1–3 min per assessment on a laptop CPU |

All except Claude use the OpenAI-compatible Chat Completions format (`recon/agent.py`,
`_run_agent_openai`). Model names change over time; if one is rejected, type a current name in
the sidebar's *Model* box. If a provider errors out, the run falls back to rule-based mode and is
labeled "Rule-based (AI fallback)".

## What it does

| # | Check (tool) | What it gathers |
|---|---|---|
| 1 | `check_accessibility` | Reachability, status, response time, redirect chain, HTTPS landing |
| 2 | `check_tls_certificate` | Issuer, validity window, days to expiry, TLS version, SANs |
| 3 | `inspect_http_headers` | Server banner, CDN/WAF, cookies, 6 standard security headers |
| 4 | `discover_public_endpoints` | Homepage links, robots.txt, sitemap.xml, common public paths, forms |
| 5 | `detect_chatbot` | 18 chatbot/virtual-assistant vendor signatures plus generic indicators |
| 6 | `check_mobile_access` | Desktop vs mobile UA: blocking, m-dot redirects, viewport, app links |
| 7 | `dns_lookup` | IPv4/IPv6, reverse DNS |
| + | `compare_with_previous_scan` | Diff against the last stored assessment, ranked by severity |

**AI component.** An LLM (Claude `claude-opus-5-5` by default, or another provider: see *Choosing
the model*) is given these tools through tool use and decides which to run and in
what order, based on the analyst's request and earlier results. For example, it skips TLS when there's no
HTTPS, stops early when the site is down, and focuses on chatbot and pages when asked "did they add an AI
assistant?". It then writes the report. The UI streams each decision live.

**Guardrails.**
- Every tool call is checked against `data/approved_targets.json`. Hosts can only be added with an
  authorization reference and a confirmation checkbox.
- Even if the model asks for an off-list host, the call is blocked and logged.
- Checks are low-volume, normal-visitor requests only: no logins, fuzzing, exploitation or port scanning.

**Change detection.** Every run is stored in SQLite (`data/recon_history.db`). New runs are diffed
against the previous one (chatbot added, new pages, cert issuer or expiry, headers, server version, IPs).

## Demo script (about 5 minutes)

1. **Problem (30 s).** "You told us recon is the same every engagement and hard to scale. This automates it."
2. **Baseline.** Sidebar → *Start mock bank site* (release 1). Run reconnaissance on `http://localhost:8765`.
   Show the live log, metrics, report and raw JSON. Note the ~1–2 s runtime.
3. **The client changes their site.** Switch *Website release* to **2** (adds an Open-account page, a
   chatbot widget and a server upgrade). Run again. The **Changes since last assessment** table flags
   "Chatbot present False → True (Ada)" and "/open-account" as HIGH/MEDIUM. Tie this to his AI-agent red-teaming line.
4. **Guardrail.** Type `https://google.com` and run it. The scope guardrail blocks it.
5. **Real site.** Run `https://example.com` to show live TLS and DNS results.
6. **AI agent mode** (if a key is set). Ask *"Has the client added a chatbot or new account-opening pages?"*
   and show the agent picking only the relevant tools.
7. **Ask Jason.** Which 5–10 checks does his team actually do every time? Which client sites can we test
   on? Does Tor/VPN/geo-IP access testing belong in scope for the next iteration?

## Not in this MVP (next steps)
- Access from Tor, VPN and foreign IPs (Jason's list): needs proxy infrastructure.
- Scheduled re-scans and alerts on high-severity changes.
- Evaluation against manual results (target: ≥90% agreement, ≥50% time saved).

## Layout
```
app.py                 Streamlit UI
recon/tools.py         7 passive recon checks
recon/agent.py         LLM tool-use orchestrator (Claude or OpenAI-compatible) + rule-based fallback + report template
recon/providers.py     Model provider settings (Claude, Groq, Gemini, xAI, Ollama)
recon/store.py         SQLite history and change detection
recon/scope.py         Approved-target guardrail
mock_site/server.py    Fictional bank site (release 1/2) used as a safe demo target
```
