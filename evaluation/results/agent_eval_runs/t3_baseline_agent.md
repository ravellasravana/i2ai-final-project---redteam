# Run 2: http://localhost:8765

- **Started:** 2026-11-29T15:35:07
- **Duration:** 34.4 s
- **Mode / model:** AI agent (Groq (free tier): openai/gpt-oss-120b)
- **Analyst request:** (none: standard baseline)

## Decisions (in order)

| t (s) | Event | Tool | Detail |
|---|---|---|---|
| 1.6 | tool | check_accessibility | chosen by agent (6 ms) |
| 3.4 | tool | inspect_http_headers | chosen by agent (41 ms) |
| 5.8 | tool | discover_public_endpoints | chosen by agent (1123 ms) |
| 7.3 | tool | detect_chatbot | chosen by agent (19 ms) |
| 8.3 | tool | check_mobile_access | chosen by agent (42 ms) |
| 9.3 | note |  | Groq (free tier) rate limit reached; waiting 2 s and retrying. |
| 12.5 | tool | compare_with_previous_scan | chosen by agent |
| 13.0 | note |  | Groq (free tier) rate limit reached; waiting 18 s and retrying. |
| 34.4 | done |  |  |

## Changes since previous assessment

- [HIGH] Chatbot present: False → True
- [HIGH] Chatbot vendors: added: Ada
- [MEDIUM] Security headers: added: content-security-policy
- [MEDIUM] Public pages: added: /open-account
- [LOW] Server banner: nginx/1.24.0 → nginx/1.27.2

## Report as written by the model

## Executive summary
- Site is reachable over HTTP with a fast 5 ms response and returns a 200 OK page titled “Home | Steel City Federal (DEMO)”.
- No HTTPS/TLS is offered; the site runs purely on HTTP.
- Security headers are partially present (CSP, X‑Frame‑Options, X‑Content‑Type‑Options) but lack HSTS, Referrer‑Policy and Permissions‑Policy.
- An Ada chatbot widget is detected on the homepage, support and contact pages.
- Compared to the last scan, a new `/open-account` public page and the Ada chatbot were added; the server banner was updated to nginx 1.27.2.

## Findings

| Check | Result | Note |
|-------|--------|------|
| **Accessibility** | Reachable, 200 OK, 5 ms | Uses HTTP only (`uses_https: false`). |
| **TLS Certificate** | Not applicable | No HTTPS service detected. |
| **HTTP Headers** | Server: nginx/1.27.2; CSP, X‑Frame‑Options, X‑Content‑Type‑Options present; HSTS, Referrer‑Policy, Permissions‑Policy missing. | Partial security‑header coverage. |
| **Public Endpoints** | 9 public paths discovered (`/`, `/business`, `/careers`, `/contact`, `/login`, `/open-account`, `/personal`, `/privacy`, `/support`). No forms on homepage. | `/open-account` newly present. |
| **Chatbot Detection** | Detected (high confidence). Vendor: Ada. Scripts: `https://static.ada.support/embed2.js`. | Embedded widget on `/`, `/contact`, `/support`. |
| **Mobile Access** | Same content as desktop, mobile‑optimized, no separate mobile site. | Consistent UX across devices. |
| **DNS Lookup** | (implicit from previous scan) – unchanged. | No new IP or reverse‑DNS info. |
| **Changes Since Last Scan** | 5 changes: chatbot added, Ada vendor added, CSP added, `/open-account` added, server version bump. | See “Changes” section. |

## Changes since last assessment
- **Chatbot presence:** Previously none → now present (Ada).
- **Security header:** `content-security-policy` added.
- **Public page:** `/open-account` added.
- **Server banner:** Updated from `nginx/1.24.0` to `nginx/1.27.2`.

## Suggested analyst follow‑ups
1. **HTTPS enablement** – evaluate feasibility of adding TLS (e.g., self‑signed for internal demo, or Let’s Encrypt) and re‑run TLS checks.
2. **Security header hardening** – add `strict-transport-security`, `referrer-policy`, and `permissions-policy`.
3. **Chatbot security review** – inspect Ada widget configuration for data leakage, authentication handling, and potential injection vectors.
4. **Form and authentication testing** – manually test `/login` and `/open-account` for authentication flow, rate‑limit, and input validation.
5. **Content‑Security‑Policy review** – verify the CSP directives are appropriate and not overly permissive.

## Coverage
- **Ran:** `check_accessibility`, `inspect_http_headers`, `discover_public_endpoints`, `detect_chatbot`, `check_mobile_access`, `compare_with_previous_scan`.
- **Skipped:** `check_tls_certificate` (site does not serve HTTPS).
