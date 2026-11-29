# Custom agent tools

Task 6 (Overview technical requirement 3): Claude can call at least five custom project tools.

The agent registers **8 custom tools**: the 7 passive checks in [`recon/tools.py`](../recon/tools.py)
plus `compare_with_previous_scan`. In AI agent mode, [`recon/agent.py`](../recon/agent.py) sends
them to Claude in `_tool_schemas()`. Each tool has:

- a description written for the model (`TOOL_DESCRIPTIONS`) that states its purpose, when to use it,
  its input, what it returns and its constraints;
- a strict JSON input schema (`"strict": true`, `additionalProperties: false`). The 7 checks take
  exactly one `url`; the compare tool takes nothing.

Every model-requested call goes through `ReconRun._run_tool`. That function runs the scope guardrail
before the tool sends anything, records timing and the result in the live trace, and turns errors
into findings, so one failing check never stops the assessment.

## The tools

| Tool | Purpose | Input | Returns (main fields) | Constraints |
|---|---|---|---|---|
| `check_accessibility` | Is the site up? Status, speed, redirects, HTTPS landing | `url` | `reachable`, `status_code`, `response_time_ms`, `final_url`, `redirect_chain`, `uses_https` | 1 page load; tries https, then http |
| `check_tls_certificate` | Certificate health | `url` | `https_available`, `certificate_valid`, `issuer`, `valid_until`, `days_until_expiry`, `tls_version`, SANs | 1 TLS handshake; only useful if HTTPS is served |
| `inspect_http_headers` | Technology banners and security headers | `url` | `server`, `x_powered_by`, `security_headers_present/missing` (6 headers), `cookies_set`, `cdn_or_waf` | 1 page load |
| `discover_public_endpoints` | Public attack surface | `url` | `homepage_links`, `robots_disallow`, `sitemap_pages`, `common_paths_found`, `forms_on_homepage`, `total_public_paths` | About 13 requests, 0.1 s apart; fixed list of 10 paths; no crawling, no form submission, does not open robots-disallowed paths |
| `detect_chatbot` | Chatbot / AI-assistant presence | `url` | `chatbot_detected`, `vendors`, `generic_indicators`, `pages_scanned`, `third_party_scripts`, `confidence` | Static HTML of 4 pages; never talks to the bot; misses widgets that JavaScript loads later |
| `check_mobile_access` | Desktop vs phone experience | `url` | per-UA status/final URL/bytes, `mobile_accessible`, `separate_mobile_site`, `mobile_optimized` | 2 page loads with different User-Agents |
| `dns_lookup` | Hosting footprint | `url` | `resolved`, `ipv4`, `ipv6`, `reverse_dns` | DNS only; works when the site is down |
| `compare_with_previous_scan` | What changed since last time | none | `changes` (area, severity, before/after), `change_count` | Uses only stored data; no network |

All 7 network tools refuse off-list hosts. The guardrail returns `{"error": "OUT_OF_SCOPE"}` to the
model, and no request is sent. See [guardrails.md](guardrails.md).

## How the descriptions guide behavior

The model only sees the system prompt and these descriptions, so the descriptions carry the decision
rules. Some examples:

| Description text | Behavior it is meant to produce |
|---|---|
| `check_accessibility`: "Usually the first check; if it reports reachable=false, most other checks are pointless." | Start with reachability and stop early on a dead site, calling only `dns_lookup` (whose description says it "works even when the site is down"). |
| `check_tls_certificate`: "skip it when check_accessibility shows uses_https=false" | On the plain-HTTP mock bank, the model can skip TLS and say why in the report's Coverage section. |
| `detect_chatbot` / `discover_public_endpoints`: "Use when the analyst asks about chatbots / pages, forms or account opening" | For "Has the client added a chatbot or new account-opening pages?", the agent can run only accessibility, chatbot, endpoints and compare, not all 8 tools. |
| `detect_chatbot`: "Static HTML only ... misses widgets injected later by JavaScript" | The model should report "none found" carefully, not as proof that there is no chatbot. |
| "Off-list hosts are refused (OUT_OF_SCOPE)" in every description | The model knows a refusal is a scope decision, not a network failure, and shouldn't retry with variations. |

The rule-based fallback (`ReconRun._run_rules`) applies the same rules in code: it skips TLS on
HTTP-only sites, checks only DNS when a site is unreachable, and narrows to 3 tools when the request
mentions chatbots or assistants. That gives the two modes a shared baseline for Task 3.

## Verification

```powershell
.venv\Scripts\python.exe -m evaluation.check_tools
```

The script checks registration and descriptions, runs every tool through `_run_tool` against mock
release 2, and confirms an off-list URL is refused. Output:
[`evaluation/results/tool_registration.md`](../evaluation/results/tool_registration.md).

With `ANTHROPIC_API_KEY` set in `.env`, add `--live`. The script then sends the chatbot / new-pages
request to Claude and records which tools the model chose, in order. That is the evidence still
needed for "check tool registration and execution in agent mode".
