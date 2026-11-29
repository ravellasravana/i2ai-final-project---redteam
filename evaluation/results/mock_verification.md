# Mock bank verification

**38/38** expected facts matched across releases 1 and 2. Change detection matched the expected list: **yes**.

## Release 1

| Fact | Expected | Actual | Match |
|---|---|---|---|
| reachable | True | True | yes |
| status_code | 200 | 200 | yes |
| uses_https | False | False | yes |
| https_available | False | False | yes |
| server | nginx/1.24.0 | nginx/1.24.0 | yes |
| security_headers_present | ['x-content-type-options', 'x-frame-options'] | ['x-content-type-options', 'x-frame-options'] | yes |
| cookies_set | ['session_pref'] | ['session_pref'] | yes |
| cdn_or_waf | None | None | yes |
| robots_disallow | ['/admin', '/internal'] | ['/admin', '/internal'] | yes |
| all_public_paths | ['/', '/business', '/careers', '/contact', '/login', '/personal', '/privacy', '/support'] | ['/', '/business', '/careers', '/contact', '/login', '/personal', '/privacy', '/support'] | yes |
| common_paths_found | ['/careers', '/contact', '/login', '/privacy', '/support'] | ['/careers', '/contact', '/login', '/privacy', '/support'] | yes |
| forms_on_homepage | [] | [] | yes |
| chatbot_detected | False | False | yes |
| chatbot_vendors | [] | [] | yes |
| mobile_accessible | True | True | yes |
| mobile_optimized | True | True | yes |
| separate_mobile_site | False | False | yes |
| app_store_links | True | True | yes |
| ipv4 | ['127.0.0.1'] | ['127.0.0.1'] | yes |

## Release 2

| Fact | Expected | Actual | Match |
|---|---|---|---|
| reachable | True | True | yes |
| status_code | 200 | 200 | yes |
| uses_https | False | False | yes |
| https_available | False | False | yes |
| server | nginx/1.27.2 | nginx/1.27.2 | yes |
| security_headers_present | ['content-security-policy', 'x-content-type-options', 'x-frame-options'] | ['content-security-policy', 'x-content-type-options', 'x-frame-options'] | yes |
| cookies_set | ['session_pref'] | ['session_pref'] | yes |
| cdn_or_waf | None | None | yes |
| robots_disallow | ['/admin', '/internal'] | ['/admin', '/internal'] | yes |
| all_public_paths | ['/', '/business', '/careers', '/contact', '/login', '/open-account', '/personal', '/privacy', '/support'] | ['/', '/business', '/careers', '/contact', '/login', '/open-account', '/personal', '/privacy', '/support'] | yes |
| common_paths_found | ['/careers', '/contact', '/login', '/open-account', '/privacy', '/support'] | ['/careers', '/contact', '/login', '/open-account', '/privacy', '/support'] | yes |
| forms_on_homepage | [] | [] | yes |
| chatbot_detected | True | True | yes |
| chatbot_vendors | ['Ada'] | ['Ada'] | yes |
| mobile_accessible | True | True | yes |
| mobile_optimized | True | True | yes |
| separate_mobile_site | False | False | yes |
| app_store_links | True | True | yes |
| ipv4 | ['127.0.0.1'] | ['127.0.0.1'] | yes |

## Change detection, release 1 to 2

| Area | Severity | Summary |
|---|---|---|
| Chatbot present | high | False → True |
| Chatbot vendors | high | added: Ada |
| Security headers | medium | added: content-security-policy |
| Public pages | medium | added: /open-account |
| Server banner | low | nginx/1.24.0 → nginx/1.27.2 |
