# Task 4: accuracy and time savings

Unit of agreement: one fact from the 38-fact sheet (19 facts x mock releases 1 and 2). Manual reference: [`manual_baseline/`](../manual_baseline/) (Ahmed, 2026-11-30).

## Accuracy (E5, target >= 90%)

| Comparison | Agreement | Target met |
|---|---|---|
| Manual baseline vs expected values (validity check) | 38/38 | - |
| **Checklist mode vs manual** (live, both releases) | **38/38 (100%)** | yes |
| **AI agent vs manual** (release 2, Task 3 run) | **17/17 facts it checked (100%)**; 2 of 19 not checked (skipped DNS, TLS); 0 wrong | yes (coverage 89%) |

Both sides also found the same 5 intended changes between releases (manual: `report_release2.md`; automated: Task 3). The manual analyst added 3 extra observations (CSP blocking chatbot requests, response time, common-path count) and rated the new account page HIGH where the tool rates new pages MEDIUM.

## Time (E6, target >= 50% saved)

| Run | Inspection | Writing | Review | Total |
|---|---|---|---|---|
| Manual, release 1 (first) | 15 min | 15 min | 15 min | **45 min** |
| Manual, release 2 (repeat) | 16 min | 16 min | 14 min | **46 min** |

Automated = run time + analyst review and corrections. Review of an automated report **hasn't been timed yet**, so the estimate uses the manual analyst's own review phase (14.5 min) as a stand-in.

| Mode | Run time | Break-even review time for 50% | Est. saved vs manual baseline (45.5 min) | Est. saved vs client's 1-3 h |
|---|---|---|---|---|
| checklist | 1.3 s | 22.7 min | **68%** | 76%-92% |
| agent | 34.4 s | 22.2 min | **67%** | 75%-92% |

Reading it: the 50% target holds as long as an analyst can review and correct the automated report in under about 22 minutes.

## Caveats

- The manual baseline is AI-assisted (ChatGPT guidance, interpretation, severity and drafting), disclosed in the reports; one analyst; self-reported phase times.
- Review and correction of the automated report has not been timed; estimates use the manual analyst's own review phase as a stand-in.
- Mock bank only, not the client's real sites.
