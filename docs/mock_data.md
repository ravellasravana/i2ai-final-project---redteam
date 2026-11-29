# Mock data quality

Task 9 (Overview technical requirement 6). The demo target is a fictional bank, "Steel City Federal",
served by [`mock_site/server.py`](../mock_site/server.py) on `http://localhost:8765`. It has two
releases, switched from the app sidebar (it writes `data/mock_version.txt`; the server re-reads that
file on every request).

## Releases and intended differences

| Aspect | Release 1 (baseline) | Release 2 (client "updates" the site) | Why it's there |
|---|---|---|---|
| Public pages | 8: `/`, `/personal`, `/business`, `/login`, `/support`, `/contact`, `/privacy`, `/careers` | adds `/open-account`, linked from the nav and in the sitemap | New account-opening flow = new fraud surface the red team would test |
| Forms | sign-in form on `/login` | adds an application form on `/open-account` | Real account-opening pages collect personal data |
| Chatbot | none | Ada embed script (`static.ada.support/embed2.js`) plus a "Penny, our virtual assistant" widget on every page | The client's main concern: banks adding AI assistants (AI-agent red-teaming) |
| Server banner | `nginx/1.24.0` | `nginx/1.27.2` | Version change the diff reports as low severity |
| Security headers | `X-Content-Type-Options`, `X-Frame-Options` (2/6) | adds `Content-Security-Policy` (3/6) | Typical header drift after a front-end change |
| Unchanged both releases | plain HTTP only, `session_pref` HttpOnly cookie, robots.txt disallows `/admin` and `/internal`, viewport meta, App Store link, resolves to 127.0.0.1 | | Gives stable facts so false "changes" would show up |

The exact expected values are in [`evaluation/expected_findings.json`](../evaluation/expected_findings.json).
They were written by reading the server code, not by copying tool output.

## Does the mock produce the intended findings?

```powershell
.venv\Scripts\python.exe -m evaluation.verify_mock
```

Result ([`evaluation/results/mock_verification.md`](../evaluation/results/mock_verification.md)):
**38/38 expected facts matched** across both releases. Change detection between release 1 and 2
reported exactly the 5 intended changes and nothing else:

| Area | Severity | Change |
|---|---|---|
| Chatbot present | high | False → True |
| Chatbot vendors | high | added: Ada |
| Security headers | medium | added: content-security-policy |
| Public pages | medium | added: /open-account |
| Server banner | low | nginx/1.24.0 → nginx/1.27.2 |

This shows the mock and the tools agree with the mock's design. It doesn't measure accuracy on real
bank websites; Tasks 2 and 4 cover the manual comparison.

## What real-world conditions it represents

- A bank brochure site with typical retail pages, a sign-in form, robots.txt and sitemap.
- A vendor chatbot added through a third-party embed script, which is how Ada, Intercom, Glia and
  similar products usually ship.
- A new account-opening page and header/version drift between two assessments: the "what changed
  since last time" case the client described.
- Partial security-header coverage, which is common in practice.

## What it can't establish

| Limitation | Effect on conclusions |
|---|---|
| No HTTPS | `check_tls_certificate` only exercises its "no HTTPS" path. Use `https://example.com` (in scope) to show real certificate parsing. |
| No CDN/WAF, bot protection or rate limiting | Can't show how tools behave when a real bank blocks automated clients or returns challenge pages. |
| Chatbot is in static HTML | Real widgets are often injected by JavaScript or tag managers after load. The tool reads static HTML only, so on real sites it can miss bots the mock always exposes. |
| Clean, deterministic markup | Real sites have broken HTML, many third-party scripts and A/B variants. Results here are a best case. |
| Single host on 127.0.0.1, no redirects | Doesn't exercise cross-domain redirects, separate mobile sites (`m.` domains), multiple IPs or reverse DNS. |
| Only two releases and one kind of change each | Doesn't test removals (chatbot taken down, page deleted), certificate renewal or outages. Those diff paths are only unit-level. |
| Tor/VPN/geo-IP access | Out of scope for the MVP; the mock serves everyone the same content. |

Possible next releases: release 3 with a JavaScript-injected chatbot and a removed page, and an
HTTPS variant with a self-signed or near-expiry certificate.
