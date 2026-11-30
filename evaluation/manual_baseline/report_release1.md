# Reconnaissance Report — Mock Website Release 1

| Field | Details |
|---|---|
| Engagement | I2AI Final Project — Task 2 |
| Target | http://localhost:8765 |
| Authorization reference | Course project local mock website |
| Assessment date | November 30, 2026 |
| Mode | Manual inspection with AI guidance |
| Analyst | Ahmed Elabd |
| Analyst request | Standard baseline |
| Previous assessment | None |

## Executive summary

- The target is reachable and returns HTTP 200 OK.
- The mobile document request took 12 ms.
- The website uses HTTP. The HTTPS connection attempt failed.
- No active chatbot or AI assistant was detected on the inspected pages.
- Eight public paths were identified through the sitemap.
- Five of the ten common endpoints displayed existing pages, including login, support, contact, careers and privacy.
- This is the first assessment of the target.

## Findings

| Check | Result | Note | Evidence |
|---|---|---|---|
| Accessibility | Reachable; HTTP 200 | Website loaded successfully over HTTP | r1_accessibility.png |
| HTTPS / TLS | Not available | Chrome returned ERR_SSL_PROTOCOL_ERROR | r1_https.png |
| HTTP headers | 2/6 security headers | Advertised server: nginx/1.24.0. X-Frame-Options and X-Content-Type-Options present. HSTS, CSP, Referrer-Policy and Permissions-Policy absent. | r1_headers.png |
| Cookies and CDN/WAF | Cookie present; CDN/WAF not detected | session_pref cookie with HttpOnly attribute. No visible CDN/WAF indicators. | r1_headers.png |
| Public endpoints | 8 sitemap paths | Five common endpoints visually confirmed. Individual HTTP status codes not independently recorded. | r1_sitemap.png |
| Robots.txt | Two disallowed paths | /admin and /internal. Neither was accessed. | r1_robots.png |
| Homepage forms | None observed | Full source verification remains outstanding. | r1_home_source.png |
| Chatbot | Not detected | Homepage, support, help and contact sources inspected. No active chatbot or identifiable vendor observed. | r1_home_source.png, r1_support_source.png, r1_help_source.png, r1_contact_source.png |
| Mobile | Accessible; viewport meta present | iPhone emulation at 393 x 852. No separate mobile redirect observed. Generic Apple App Store link present. | r1_mobile.png, r1_home_source.png |
| DNS | Resolved successfully | IPv4: 127.0.0.1. IPv6: ::1. | r1_dns.png |

### Public paths identified

- /
- /personal
- /business
- /login
- /support
- /contact
- /privacy
- /careers

### Common endpoints tested

| Endpoint | Observation |
|---|---|
| /login | Page found |
| /signin | Page not found |
| /open-account | Page not found |
| /support | Page found |
| /contact | Page found |
| /help | Page not found |
| /careers | Page found |
| /privacy | Page found |
| /.well-known/security.txt | Page not found |
| /api | Page not found |

These endpoint classifications are based on displayed page
content rather than individually recorded HTTP status codes.

## Changes since last assessment

First assessment for this target. No previous release
assessment is available for comparison.

## Suggested analyst follow-ups

- Investigate the absence of HTTPS and the four missing
  security headers.
- Verify the HTTP status codes of the common endpoints.
- Confirm homepage form detection against the complete source.
- Compare public endpoints, chatbot availability, security
  headers and mobile behavior against Release 2.
- Tor, VPN and foreign IP testing is not applicable to the
  localhost mock environment.
- Any additional security testing requires separate authorization.

## Coverage

Ran: Accessibility, HTTPS/TLS, HTTP headers, public endpoints,
chatbot detection, mobile inspection and local DNS resolution.

Skipped: External geographic access testing because the
target is a local mock website.

Scope restrictions: Disallowed paths /admin and /internal
were not accessed.

No automated reconnaissance tool was used. Expected findings
were not consulted.

The inspection was performed manually using Google Chrome
DevTools and macOS Terminal. The macOS dscacheutil command
was substituted for PowerShell Resolve-DnsName.

ChatGPT provided procedural guidance, interpretation and
report drafting assistance. This run should therefore be
classified as an AI-assisted manual baseline rather than
a strictly unassisted manual baseline.

## Analyst review

- [ ] Every statement traced to raw findings and evidence.
- [ ] Evidence filenames and CSV values verified.
- HIGH changes: Not applicable to the first assessment.
- Unsupported claims removed or corrected: Count not recorded.
- Reviewed by: Ahmed Elabd.
- Review date: November 30, 2026.
- Review time: 15 minutes.

