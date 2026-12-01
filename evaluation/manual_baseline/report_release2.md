# Reconnaissance Report — Mock Website Release 2

| Field | Details |
|---|---|
| Engagement | I2AI Final Project — Task 2 |
| Target | http://localhost:8765 |
| Authorization reference | Course project local mock website |
| Assessment date | November 30, 2026 |
| Mode | Manual inspection with AI guidance |
| Analyst | Ahmed Elabd |
| Analyst request | Standard baseline |
| Previous assessment | Release 1, November 30, 2026 |

## Executive summary

- The target remains reachable and returns HTTP 200 OK.
- The mobile document request took 21 ms.
- HTTPS remains unavailable.
- A new virtual assistant named Penny was detected, with Ada identified as the chatbot vendor.
- Nine public paths were identified, compared with eight in Release 1.
- A new online account-opening page is available.
- Security header coverage increased from two to three of the six evaluated headers.
- Several chatbot network requests were blocked by the Content Security Policy.

## Findings

| Check | Result | Note | Evidence |
|---|---|---|---|
| Accessibility | Reachable; HTTP 200 | Homepage loaded over HTTP | r2_accessibility.png |
| HTTPS / TLS | Not available | ERR_SSL_PROTOCOL_ERROR | r2_https.png |
| HTTP headers | 3/6 security headers | Advertised server nginx/1.27.2. CSP, X-Frame-Options and X-Content-Type-Options present. HSTS, Referrer-Policy and Permissions-Policy absent. | r2_accessibility.png |
| Cookies and CDN/WAF | Cookie present; CDN/WAF not detected | session_pref cookie with HttpOnly attribute. No visible CDN/WAF indicators. | r2_accessibility.png |
| Public endpoints | 9 public paths | New /open-account endpoint. Six common endpoints visually confirmed. | r2_sitemap.png, r2_home_source.png |
| Robots.txt | Two disallowed paths | /admin and /internal remain disallowed and were not accessed. | r2_robots.png |
| Homepage forms | None | No form present in homepage source. Account-opening and login forms exist on separate pages. | r2_home_source.png |
| Chatbot | Detected: Ada | Penny virtual assistant and Ada embed script identified. Full conversational functionality not confirmed. | r2_home_source.png, r2_support_source.png, r2_help_source.png, r2_contact_source.png |
| Mobile | Accessible; viewport meta present | iPhone emulation at 393 x 852. HTTP 200, 21 ms. No separate mobile redirect. Some chatbot requests blocked by CSP. | r2_mobile.png |
| DNS | Resolved successfully | IPv4: 127.0.0.1. IPv6: ::1. | r2_dns.png |

### Public paths identified

- /
- /personal
- /business
- /login
- /support
- /contact
- /privacy
- /careers
- /open-account

### Common endpoints tested

| Endpoint | Observation |
|---|---|
| /login | Page found |
| /signin | Page not found |
| /open-account | Page found |
| /support | Page found |
| /contact | Page found |
| /help | Page not found |
| /careers | Page found |
| /privacy | Page found |
| /.well-known/security.txt | Page not found |
| /api | Page not found |

Endpoint classifications are based on displayed page
content rather than individually recorded HTTP status codes.

## Changes since last assessment

| Severity | Area | Release 1 | Release 2 |
|---|---|---|---|
| HIGH | Chatbot integration | Not detected | Ada virtual assistant named Penny detected |
| HIGH | Account-opening functionality | Page not found | New public account-opening page with form |
| MEDIUM | Security headers | 2/6 | 3/6; Content Security Policy added |
| MEDIUM | Chatbot network behavior | No chatbot detected | Several Ada requests blocked by CSP |
| LOW | Advertised server version | nginx/1.24.0 | nginx/1.27.2 |
| LOW | Public path count | 8 | 9 |
| LOW | Common endpoints found | 5 | 6 |
| LOW | Mobile document request time | 12 ms | 21 ms |

Severity ratings are analyst judgments about the relevance
of changes to reconnaissance and future assessment scope.
They do not establish confirmed security vulnerabilities.

The response time difference is based on individual requests
and does not establish a performance regression.

### Unchanged findings

- Homepage remains reachable with HTTP 200.
- HTTPS remains unavailable.
- HttpOnly session_pref cookie remains present.
- No visible CDN/WAF indicators were detected.
- Robots.txt restrictions remain unchanged.
- No homepage form was observed.
- Mobile accessibility and viewport configuration remain present.
- No separate mobile website was observed.
- Generic Apple App Store link remains present.
- IPv4 and IPv6 resolution remain unchanged.

## Suggested analyst follow-ups

- Scope the newly introduced chatbot and account-opening
  page for a separately authorized assessment.
- Investigate CSP restrictions affecting chatbot requests.
- Verify individual endpoint HTTP status codes.
- Investigate the continued absence of HTTPS and the three
  missing security headers.
- Tor, VPN and foreign IP testing is not applicable to
  the localhost mock environment.
- Do not submit account information or interact with external
  chatbot services without separate authorization.

## Coverage

Ran: Accessibility, HTTPS/TLS, HTTP headers, public endpoints,
chatbot detection, mobile inspection, DNS resolution and
comparison against Release 1.

Skipped: External geographic access testing and functional
chatbot testing.

Scope restrictions: Disallowed paths /admin and /internal
were not accessed.

No automated reconnaissance tool was used. Expected findings
were not consulted.

The inspection was performed manually using Google Chrome
DevTools and macOS Terminal. The macOS dscacheutil command
was substituted for PowerShell Resolve-DnsName.

Browser extensions generated additional network requests;
these were not attributed to the target website.

ChatGPT provided procedural guidance, interpretation,
severity classification and report drafting assistance.
This run is therefore classified as an AI-assisted manual
baseline rather than a strictly unassisted manual baseline.

## Analyst review

- [ ] Every statement traced to raw findings and evidence.
- [ ] Evidence filenames and CSV values verified.
- [ ] HIGH changes confirmed against screenshots.
- Unsupported claims removed or corrected: Count not recorded.
- Reviewed by: Ahmed Elabd.
- Review date: November 30, 2026.
- Review time: 14 minutes.
