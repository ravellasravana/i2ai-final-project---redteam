# Evidence review checklist

Go through this before the report leaves the team. Record the corrections you make, because Task 4
counts review and correction time.

## Traceability
- [ ] Each row in *Findings* matches a field in the raw findings JSON (`findings.<tool>.<field>`).
- [ ] Each change in *Changes since last assessment* appears in the stored diff (History tab), with
      the same severity.
- [ ] No vendor, version, page or number appears in the text unless it's in the raw data.
      Count each one that isn't as an **unsupported claim**.

## Weak negatives
- [ ] "No chatbot" is written as "not detected in static HTML of /, /support, /help, /contact".
- [ ] "No page X" is written as "not linked, not in sitemap and not in the common-path list".
- [ ] TLS "not available" was confirmed by trying `https://` in a browser.

## Confirm HIGH-severity items by hand
- [ ] Chatbot added or removed: open the page, screenshot the widget or its absence.
- [ ] HTTPS lost or reachability changed: reload in a browser.
- [ ] New forms: open the page, screenshot it. **Don't submit anything.**

## Scope
- [ ] The Coverage section lists any `blocked` tool calls, and none were retried another way.
- [ ] Any `redirect_blocked_out_of_scope` finding (the site redirects to an unapproved host) is passed
      to the engagement lead. That host was not contacted; add it only with client approval.

## Sign-off
- Corrections made: ___ Unsupported claims removed: ___ Review time: ___ min
- Reviewer: __________ Date: __________
