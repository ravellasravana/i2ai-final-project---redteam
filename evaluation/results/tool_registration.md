# Tool registration check

- Tools registered with Claude: **8** (8 custom project tools)
- At least five custom tools: **yes**
- Every description states input, returns and constraints; every schema strict: **yes**

## Execution through the agent's tool path (mock bank, release 2)

| Tool | OK | Result |
|---|---|---|
| `check_accessibility` | yes | reachable=True status=200 |
| `check_tls_certificate` | yes | https_available=False (correct: the mock bank serves plain HTTP only) |
| `inspect_http_headers` | yes | server=nginx/1.27.2 present=3/6 |
| `discover_public_endpoints` | yes | 9 public paths |
| `detect_chatbot` | yes | chatbot_detected=True vendors=['Ada'] |
| `check_mobile_access` | yes | mobile_accessible=True optimized=True |
| `dns_lookup` | yes | ipv4=['127.0.0.1'] |
| `detect_chatbot (off-list url)` | yes | error=OUT_OF_SCOPE (expected OUT_OF_SCOPE) |

## Live Claude run

Skipped: run with --live.
