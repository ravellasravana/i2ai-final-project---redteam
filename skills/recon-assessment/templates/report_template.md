# Reconnaissance report: {{client}} ({{target_url}})

| | |
|---|---|
| Engagement | {{engagement_id}} |
| Authorization reference | {{authorization_reference}} |
| Assessment date | {{date}} |
| Mode | {{AI agent / Rule-based / Manual}} |
| Analyst request | {{request or "standard baseline"}} |
| Previous assessment | {{date or "none"}} |

## Executive summary
- Target is {{reachable / not reachable}} ({{HTTP status}}, {{response time}} ms, {{HTTPS / HTTP only}}).
- Chatbot / AI assistant: {{detected (vendor) / not detected}}.
- {{N}} public pages/endpoints identified; {{notable ones, e.g. account opening}}.
- {{most important change since last assessment, or "first assessment"}}

## Findings
| Check | Result | Note | Evidence |
|---|---|---|---|
| Accessibility | | | |
| HTTPS / TLS | | | |
| HTTP headers | {{n}}/6 security headers | Server: ; missing: | |
| Public endpoints | {{n}} public paths | | |
| Chatbot | | | |
| Mobile | | | |
| DNS | | | |

## Changes since last assessment
| Severity | Area | Before | After |
|---|---|---|---|
| | | | |

{{or "First assessment for this target."}}

## Suggested analyst follow-ups
- Manually verify access via Tor, VPN and foreign IP addresses (not automated).
- {{new pages or chatbots to scope for the next test phase, which needs separate authorization}}

## Coverage
Ran: {{checks}}. Skipped: {{checks and why}}. Blocked by scope guardrail: {{none / calls}}.

## Analyst review
- [ ] Every statement traced to raw findings ([evidence checklist](evidence_review_checklist.md))
- [ ] HIGH changes confirmed by hand, screenshots attached
- Unsupported claims removed or corrected: {{count}}
- Reviewed by: {{name}}, {{date}}, review time {{minutes}} min
