# Target authorization: passive reconnaissance

Fill in one per host before it's added to `data/approved_targets.json`. The *Authorization
reference* field in the app should point to this record (e.g. its file name or the email that
approved it).

| Field | Value |
|---|---|
| Client organization | |
| Client contact who approved | |
| Host(s) in scope | e.g. `www.example-bank.com` (exact host) |
| Include subdomains? | yes / no. The app currently treats every listed host as including its subdomains; list subdomains here explicitly if the client does not own all of them. |
| Ports / schemes | e.g. 443 (https), 80 (http redirect only) |
| Approved activities | Passive only: page loads, robots.txt, sitemap.xml, a fixed list of common public paths, TLS handshake, DNS lookups, desktop and mobile User-Agents |
| Not approved | Logins, form submission, credential testing, fuzzing, port scanning, interacting with chatbots, high-rate requests |
| Valid from / until | |
| Written approval (email/ticket ID) | |
| Added to app by / date | |
