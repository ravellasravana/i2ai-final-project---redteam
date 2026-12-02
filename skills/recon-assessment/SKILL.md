---
name: recon-assessment
description: Run a passive reconnaissance assessment of a client-approved bank or financial-institution website with the Recon Assistant, review the evidence, and write the standard analyst report. Use for baseline recon, "what changed since last time", and "has the client added a chatbot / new pages" requests. Not for exploitation, credential testing or any target without written authorization.
---

# Recon assessment

The repeatable first phase of a red-team engagement: is the site up, what does HTTPS look like, which
public pages exist, is there a chatbot, does it work on mobile, and what changed since the last
assessment. Passive, normal-visitor traffic only.

## 1. Confirm authorization (inputs)

Before anything runs, the target host must be on `data/approved_targets.json` with a client name and
a written authorization reference. If it isn't:

- stop and fill in [`templates/target_authorization.md`](templates/target_authorization.md) with the
  client;
- add the host in the app sidebar (*Add approved target*), which records the authorization reference;
- never work around the guardrail by trying the IP address, a look-alike host or a different scheme.

Authorized inputs are exactly: **one approved URL** and **an optional analyst request** in plain
language. Examples are in [`templates/analyst_requests.md`](templates/analyst_requests.md).

## 2. Run the assessment (tool use)

Start the app (`.venv\Scripts\python.exe -m streamlit run app.py`), enter the URL and request,
and click *Run reconnaissance*.

- **AI agent mode** (API key set): the model picks which of the 8 tools to call and in what order. See
  [`docs/tools.md`](../../docs/tools.md). Expect it to skip TLS on HTTP-only sites, stop early on
  unreachable sites, and focus on chatbot/endpoints for chatbot questions.
- **Rule-based mode** (no key): the fixed checklist runs all applicable checks.

Watch the live log. A `blocked` line means a call was outside scope. Note it in the report; don't
retry with a variation.

## 3. Review the evidence

Don't forward the generated report unchecked. Work through
[`templates/evidence_review_checklist.md`](templates/evidence_review_checklist.md). In short:

1. Every statement in the report must be backed by a field in *Raw findings* (JSON). Delete or fix
   anything that isn't. That counts as an unsupported claim in the evaluation.
2. "None found" is weak evidence for chatbots (static HTML only) and for pages (fixed path list).
   Phrase it as "not detected", never "not present".
3. For HIGH changes (chatbot added, HTTPS lost, new forms), open the page yourself and take a
   screenshot.
4. Check the Coverage section says which checks were skipped and why.

## 4. Write the report

Use [`templates/report_template.md`](templates/report_template.md), the same five sections the app
produces, plus an analyst sign-off. Download the app's `.md` report and findings `.json` and attach
both as evidence.

## 5. Follow-ups that stay manual

- Access from Tor, VPN and foreign IPs (not automated).
- Scoping new pages or chatbots for the active-testing phase, which needs a separate authorization.

## How the team and client use this

- **Analysts** follow steps 1 to 5 for each client site at the start of an engagement and again before
  each re-test, so the change table always compares like with like.
- **The client (Jason B., Red Team 27)** gets the filled report template. The authorization template
  is what he sends back before a new host is added.
- **Evaluation (Tasks 2 to 5)** uses the same report template for manual and automated runs, so
  fact-level agreement can be counted.
