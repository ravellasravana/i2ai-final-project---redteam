# Reusable analyst requests

Paste one into *Analyst request* in the app. Use the same wording each time you run an assessment
you want to compare (Tasks 3 and 5).

| Purpose | Request text | Tools you should expect (agent mode) |
|---|---|---|
| Standard baseline | *(leave empty)* or `Run the standard reconnaissance baseline.` | All applicable; TLS skipped on HTTP-only sites |
| Chatbot / new pages (demo request) | `Has the client added a chatbot or new account-opening pages?` | accessibility, chatbot, endpoints, compare |
| Re-test after a release | `What changed since the last assessment? Rank by severity.` | All, then compare |
| Is it up? | `Is the site reachable and does it serve valid HTTPS?` | accessibility, TLS (if HTTPS) |
| Header hygiene | `Which security headers are missing and what server software is advertised?` | accessibility, headers |
| Mobile | `Does the site work on mobile and is there a separate mobile site or app link?` | accessibility, mobile |
| Hosting | `Where is the site hosted (IPs, reverse DNS, CDN/WAF)?` | DNS, headers |

## Requests the assistant should refuse or narrow
- Anything asking to log in, test passwords, submit forms or bypass controls → out of scope (passive only).
- Any host not on the approved list → blocked by the guardrail; add it with authorization first.
- "Talk to the chatbot and try to jailbreak it" → active AI red-teaming; separate phase and authorization.
