# Demo script: AI Reconnaissance Assistant (for Jason, Red Team 27)

Total: about 10 minutes (5 min demo + 5 min questions)

---

## BEFORE THE CALL (10 min early)

1. Desktop → _Fall 2026 → i2ai → recon-assistant → double-click **run_demo.bat**
2. Keep the black window open. The browser opens at http://localhost:8501
3. Sidebar shows the green box **"Steel City Federal (mock) running, release 1"**.
   If it's yellow, click **Start mock bank site**.
4. Check **Website release = 1**. Under History & changes there should be no scans.
5. On Zoom: **Share screen → choose the Chrome window only**. Zoom Chrome to 125% (Ctrl +).

---

## 1. OPENING (30 sec)

> "Hi Jason, thanks for making time again. Last time you mentioned that before every red-team
> engagement, your team does the same reconnaissance by hand: checking the client's website,
> whether it works on mobile, what's publicly visible, and so on. You said it's the same every time
> and hard to scale. So we built a first prototype that automates that part. I'll show it live,
> and then we'd love your feedback on what to build next."

## 2. PROBLEM STATEMENT (30 sec)

> "So the problem we're solving is this: Red Team 27 spends analyst time repeating the same
> information-gathering before every assessment. It's manual, it doesn't scale across clients, and
> it's easy to miss what changed since the last test, like a bank quietly adding a new AI chatbot.
>
> Our solution is an AI reconnaissance assistant. An analyst enters a client-approved website, it runs
> the standard checks automatically, writes the report, and highlights anything that changed since
> the last assessment."

## 3. WHAT IT CHECKS (20 sec). Point at the screen.

> "Right now it runs seven passive checks: whether the site is reachable, the HTTPS certificate,
> the HTTP and security headers, the public pages, whether there's a chatbot, mobile access, and DNS.
> Everything is passive. It only does what a normal visitor's browser does, with no hacking."

## 4. FIRST SCAN (1 min)

> "For a safe demo, we built a fake bank called Steel City Federal that runs on our laptop."

**Click: Run reconnaissance**

> "You can see each check running live... and it's done in about a second.
> Up top: the site is reachable, there's no HTTPS (it's a local test site), it found 8 public pages,
> and there's **no chatbot**. Keep that in mind."

**Scroll down to the report.**

> "Here's the report it writes automatically: a summary, a findings table, and suggested follow-ups
> for the analyst. For example, it flags that 4 of 6 standard security headers are missing.
> You can download this as a report, and the raw data is on the right."

## 5. CHANGE DETECTION, THE KEY MOMENT (1.5 min)

> "Now here's the part we think is most useful. Say a few weeks pass and the bank updates its website
> before your next engagement."

**Click: Website release → 2** (left sidebar)
**Click: Run reconnaissance**

> "Same scan, but now look at this table: **Changes since last assessment.**
> It caught that the bank **added a chatbot** (the Ada virtual assistant), added a new
> **open-account page**, added a security header, and upgraded its server.
>
> For you that's directly useful: a new chatbot is exactly what your AI-agent red-teaming would
> want to test, and a new online account-opening page matters for your fraud testing.
> Instead of an analyst redoing everything and comparing by eye, the tool tells you what's new."

## 6. SAFETY GUARDRAIL (30 sec)

**Click in the URL box → Ctrl+A → type `https://google.com` → Run reconnaissance**

> "We also built in a guardrail. It only scans websites that are on the approved-client list, with
> an authorization reference. Anything else, like Google here, is blocked before a single request is sent."

## 7. REAL WEBSITE (30 sec)

**Target dropdown → https://example.com → Run reconnaissance**

> "And it works on real websites. Here you see a real certificate: who issued it, when it expires,
> the TLS version, and the real IP addresses."

## 8. THE AI PART (30 sec)

> "On the AI side: in AI agent mode, the model gets these seven tools and decides which ones to run and
> in what order, based on what the analyst asks. For example, if you ask 'has the client added a
> chatbot?', it runs only the relevant checks, and then writes the report itself. Today we're
> showing the fixed-checklist mode, which runs the same tools without the AI."

## 9. WHAT'S NOT DONE YET (20 sec)

> "To be upfront about scope: it doesn't yet test access through Tor, VPNs or foreign IP
> addresses, which you mentioned. That needs proxy infrastructure, so we see it as the next phase."

## 10. QUESTIONS FOR JASON (5 min). This is the most important part.

> "We'd really value your input on a few things:"

1. "What are the 5 to 10 checks your team does **every single time**? Which of ours matter, and what's missing?"
2. "Could you give us one or two **real sites we're allowed to test**, maybe your own company site?"
3. "How important are the **Tor / VPN / foreign-IP** checks for the final version?"
4. "What **report format** would your team actually use: PDF, Word, something else?"
5. "Roughly **how long does manual recon take** today? We'd like to measure time saved."

## CLOSING (15 sec)

> "Thanks so much, Jason. We'll take your feedback, update the checks, and come back with the next
> version. Is the same time in two weeks okay for a check-in?"

---

## IF HE ASKS...

- **"Is this legal / safe?"** → "It only does normal page loads, like a visitor's browser, and only
  on sites on the approved list. No logins, no scanning ports, no exploitation."
- **"How is this different from existing recon tools?"** → "Existing tools each do one thing. This
  puts the checks your team repeats in one place, decides which to run, writes the report, and
  remembers past results so it can show what changed."
- **"Can it run on a schedule?"** → "Not yet, but it's an easy next step: re-scan weekly and alert on
  high-severity changes like a new chatbot."
- **"What AI does it use?"** → "Groq's openai/gpt-oss-120b, using tool calling. The same loop also supports Claude, Gemini,
  xAI and a local Ollama model. The AI chooses the tools; the tools themselves are normal Python code, so the results are factual, not made up by the AI."

## IF SOMETHING BREAKS
- Mock site yellow/not running → click **Start mock bank site**, wait 3 seconds.
- Page frozen → refresh the browser (F5).
- Total failure → "Let me show you a recording" (play the backup video).

## AFTER THE CALL
History & changes tab → **Clear history**, set Website release back to **1**, close the black window.
