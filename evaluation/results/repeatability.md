# Task 5: three repeat runs

Same target (mock release 2), same previous assessment, same request: *Has the client added a chatbot or new account-opening pages?*

- Valid agent runs (no fallback): **3/3**
- Same set of tools every run: **yes**; same order: **no**
- Same facts every run: **yes**; same changes: **yes**
- Run time: 8.3–63.4 s (mean 38.0 s), including free-tier rate-limit waits

| Run | Tools used | Facts correct | Changes found | Report sections | Auto-flagged lines | Time |
|---|---|---|---|---|---|---|
| repeat 1 | 5: accessibility, inspect http headers, discover public endpoints, detect chatbot, compare with previous scan | 3/3 (0 not checked, 0 wrong) | 3/3 | 5/5 | 2 | 8.3 s |
| repeat 2 | 5: accessibility, inspect http headers, discover public endpoints, detect chatbot, compare with previous scan | 3/3 (0 not checked, 0 wrong) | 3/3 | 5/5 | 2 | 42.2 s |
| repeat 3 | 5: accessibility, inspect http headers, detect chatbot, discover public endpoints, compare with previous scan | 3/3 (0 not checked, 0 wrong) | 3/3 | 5/5 | 0 | 63.4 s |

## First lines of each report (wording comparison)

**Repeat 1**

> ## Executive summary
> - A new chatbot widget (Ada) is now present on the homepage, contact, and support pages.  
> - The `/open-account` page, previously absent, is now publicly reachable (HTTP 200).  
> - Security posture improved: a Content‑Security‑Policy header has been added.  
> - Server software upgraded from nginx 1.24.0 to 1.27.2.  
> - No HTTPS/TLS is in use; the site remains HTTP‑only.

**Repeat 2**

> ## Executive summary
> - A new chatbot widget (Ada) is now present on the homepage, contact and support pages.  
> - An `/open-account` page is now publicly reachable (200 OK).  
> - The server banner upgraded from nginx 1.24.0 to 1.27.2.  
> - Additional security header `content-security-policy` was added.  
> - No other major changes detected since the last assessment.

**Repeat 3**

> ## Executive summary
> - A chatbot is now present on the site (detected Ada widget on multiple pages).  
> - A new public “/open-account” page is available, indicating added account‑opening functionality.  
> - Security posture improved: a Content‑Security‑Policy header is now served.  
> - Server software upgraded to nginx 1.27.2.  
> - No TLS/HTTPS is used; the site remains HTTP‑only.

## Lines to review

- Repeat 1: [check_mobile_access not run] | **Mobile access** | (previous scan) unchanged - mobile site accessible, no new redirects. |
- Repeat 1: [dns_lookup not run] | **DNS lookup** | Resolved to 127.0.0.1 (localhost); no change. |
- Repeat 2: [check_mobile_access not run] | check_mobile_access | (previous scan) unchanged - mobile access works. |
- Repeat 2: [dns_lookup not run] | dns_lookup | Resolved to localhost (127.0.0.1) - unchanged. |

Full reports and decision logs: [`agent_eval_runs/`](agent_eval_runs/).
