"""The orchestrator: an LLM chooses and sequences recon tools, then writes the report.

The LLM is switchable (see providers.py): Claude through Anthropic's API, or Groq / Gemini /
xAI / a local Ollama model through the OpenAI-compatible format. Tools, guardrail, system prompt
and report format are identical for all of them. If no provider is configured (or the model
fails or declines), a rule-based planner runs the same tools so the demo always works.
"""
import json
import os
import time

import requests

from . import providers, store
from .scope import OutOfScopeError, assert_in_scope, normalize_url
from .tools import TOOL_LABELS, TOOLS

MODEL = providers.default_model("anthropic")  # kept for backwards compatibility
MAX_TURNS = 14

# Each description states purpose, input, output and constraints, because this text is all the
# model sees when it decides which tool to call. Every tool takes one `url` (approved target URL or
# host) and is scope-checked; an off-list host returns {"error": "OUT_OF_SCOPE"} without any request.
_SCOPE = (" Input: url of a client-approved target. Off-list hosts are refused (OUT_OF_SCOPE), and "
          "redirects to off-list hosts are not followed (reported as redirect_blocked_out_of_scope).")
TOOL_DESCRIPTIONS = {
    "check_accessibility": "Check whether the site is reachable, its HTTP status, response time, "
                           "redirect chain and whether it lands on HTTPS. Usually the first check; if "
                           "it reports reachable=false, most other checks are pointless." + _SCOPE +
                           " Returns: reachable, status_code, response_time_ms, final_url, redirect_chain, "
                           "page_title, uses_https. One page load (falls back from https to http).",
    "check_tls_certificate": "Read the HTTPS/TLS certificate: issuer, validity dates, days to expiry, "
                             "TLS version and subject alternative names. Only useful if HTTPS is served; "
                             "skip it when check_accessibility shows uses_https=false." + _SCOPE +
                             " Returns: https_available, certificate_valid, issuer, valid_until, "
                             "days_until_expiry, expiring_soon, tls_version, subject_alt_names. "
                             "One TLS handshake on port 443 (or the URL's port); no other traffic.",
    "inspect_http_headers": "Inspect HTTP response headers: server/technology banners, CDN/WAF hints, "
                            "cookies, and which of 6 standard security headers are present or missing."
                            + _SCOPE + " Returns: server, x_powered_by, security_headers_present, "
                            "security_headers_missing, cookies_set, cdn_or_waf. One page load.",
    "discover_public_endpoints": "List publicly linked pages: homepage links, robots.txt, sitemap.xml "
                                 "and a fixed list of 10 common public paths (login, open-account, "
                                 "support...). Use when the analyst asks about pages, forms or account "
                                 "opening." + _SCOPE + " Returns: homepage_links, robots_disallow, "
                                 "sitemap_pages, common_paths_found, forms_on_homepage, all_public_paths, "
                                 "total_public_paths. About 13 requests, 0.1 s apart. Does not crawl, "
                                 "submit forms, or open robots-disallowed paths.",
    "detect_chatbot": "Detect embedded chatbot / AI virtual-assistant widgets by matching about 30 vendor "
                      "signatures (Intercom, Drift, Ada, Kore.ai, LivePerson, Salesforce, Glia...) and "
                      "generic hints in the HTML of the homepage, /support, /help and /contact. Use when "
                      "the analyst asks about chatbots or AI assistants." + _SCOPE + " Returns: "
                      "chatbot_detected, vendors, generic_indicators, pages_scanned, third_party_scripts, "
                      "confidence. Static HTML only: never talks to the chatbot, and misses widgets "
                      "injected later by JavaScript.",
    "check_mobile_access": "Compare desktop vs mobile browser access: blocking, mobile redirects, "
                           "viewport/mobile optimization, app-store links." + _SCOPE + " Returns: desktop "
                           "and mobile status/final_url/bytes, mobile_accessible, separate_mobile_site, "
                           "mobile_optimized. Two page loads with different User-Agents.",
    "dns_lookup": "Resolve the host to IPv4/IPv6 addresses and reverse DNS (hosting footprint). Works even "
                  "when the site is down." + _SCOPE + " Returns: resolved, ipv4, ipv6, reverse_dns. "
                  "DNS queries only; no connection to the host.",
}

SYSTEM_PROMPT = """You are the Reconnaissance Assistant for an authorized red-team firm that tests banks \
and financial institutions for fraud and AI-agent risk. An analyst gives you a client-approved website. \
Your job is the passive information-gathering phase only.

Authorization: the target you are given has already passed the scope guardrail. It is on the \
client-approved list with written authorization (local hosts such as localhost are the firm's approved \
test fixtures). Do not judge scope yourself and do not decline the target; run the checks. If any call \
is out of scope, the tool itself refuses it with OUT_OF_SCOPE and you report that.

How to work:
- Always run at least one check before writing the report.
- Decide which checks are needed for the analyst's request and in what order; use earlier results to \
decide later steps (e.g. skip the TLS check if the site serves no HTTPS, stop early if it is unreachable, \
focus on chatbot and public pages when the analyst asks about AI assistants). Independent checks can be \
called in parallel.
- If a previous assessment exists, call compare_with_previous_scan after your checks.
- All tools are passive and scope-checked. Never suggest exploitation, credential attacks or bypasses.

When done, reply with a concise Markdown report (no preamble) with these sections:
## Executive summary  (3-5 bullets)
## Findings  (a table: Check | Result | Note)
## Changes since last assessment  (or "First assessment for this target")
## Suggested analyst follow-ups  (manual next steps, e.g. Tor/VPN/geo-IP access tests which this MVP does not automate, \
or which new pages/chatbots to scope for testing)
## Coverage  (which checks ran, which were skipped and why)"""


def _tool_schemas():
    schemas = []
    for name in TOOLS:
        schemas.append({
            "name": name,
            "description": TOOL_DESCRIPTIONS[name],
            "input_schema": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "Approved target URL or host"}},
                "required": ["url"],
                "additionalProperties": False,
            },
            "strict": True,
        })
    schemas.append({
        "name": "compare_with_previous_scan",
        "description": "Compare the results gathered so far in this assessment with the most recent "
                       "previous assessment of the same host and list what changed.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        "strict": True,
    })
    return schemas


class ReconRun:
    """One assessment. `on_event(dict)` is called for every step so the UI can stream progress."""

    def __init__(self, target: str, instruction: str = "", on_event=None, use_ai: bool = True,
                 provider: str = None, model: str = None):
        self.url = normalize_url(target)
        self.host = assert_in_scope(self.url)
        self.instruction = instruction.strip()
        self.on_event = on_event or (lambda e: None)
        self.provider = provider if provider in providers.PROVIDERS else providers.default_provider()
        self.model = (model or "").strip() or providers.default_model(self.provider)
        self.use_ai = use_ai and providers.is_configured(self.provider)
        self.findings, self.trace, self.changes = {}, [], None
        self.previous = store.latest_scan(self.host)
        # The mode string is saved with every scan, so history always shows which model ran it.
        self.mode = f"AI agent ({providers.label(self.provider, self.model)})" if self.use_ai else "Rule-based"

    # -------------------------------------------------------------- helpers
    def _emit(self, kind, **data):
        event = {"kind": kind, "t": round(time.perf_counter() - self._t0, 1), **data}
        self.trace.append(event)
        self.on_event(event)

    def _run_tool(self, name, args, reason=""):
        if name == "compare_with_previous_scan":
            if not self.previous:
                result = {"previous_scan": None, "message": "No previous assessment for this host."}
            else:
                self.changes = store.diff_findings(self.previous["findings"], self.findings)
                result = {"previous_scan_date": self.previous["started_at"], "changes": self.changes,
                          "change_count": len(self.changes)}
            self._emit("tool", tool=name, label="Change detection", reason=reason, ok=True,
                       summary=f"{len(self.changes or [])} change(s)" if self.previous else "first assessment")
            return result
        try:
            assert_in_scope(args.get("url", self.url))
            start = time.perf_counter()
            result = TOOLS[name](args.get("url", self.url))
            self.findings[name] = result
            self._emit("tool", tool=name, label=TOOL_LABELS[name], reason=reason, ok=True,
                       ms=round((time.perf_counter() - start) * 1000), result=result)
            return result
        except OutOfScopeError as e:
            self._emit("blocked", tool=name, label=TOOL_LABELS.get(name, name), reason=str(e), ok=False)
            return {"error": "OUT_OF_SCOPE", "detail": str(e)}
        except Exception as e:  # network errors etc. are findings too
            err = {"error": type(e).__name__, "detail": str(e)[:300]}
            self.findings[name] = err
            self._emit("tool", tool=name, label=TOOL_LABELS[name], reason=reason, ok=False, result=err)
            return err

    # -------------------------------------------------------------- entry point
    def run(self) -> dict:
        self._t0 = time.perf_counter()
        started = store.now_iso()
        self._emit("start", mode=self.mode, url=self.url,
                   previous=self.previous["started_at"] if self.previous else None)
        report = None
        if self.use_ai:
            try:
                report = self._run_agent()
            except Exception as e:
                self._emit("note", text=f"AI agent unavailable ({type(e).__name__}: {str(e)[:160]}). "
                                        f"Falling back to rule-based planner.")
                self.mode = "Rule-based (AI fallback)"
        if report is None:
            report = self._run_rules()
        if self.previous and self.changes is None:
            self.changes = store.diff_findings(self.previous["findings"], self.findings)
        duration = round(time.perf_counter() - self._t0, 1)
        self._emit("done", duration_s=duration)
        scan_id = store.save_scan(self.host, self.url, started, duration, self.mode, self.instruction,
                                  self.findings, self.trace, report, self.changes or [])
        return {"id": scan_id, "host": self.host, "url": self.url, "mode": self.mode, "duration_s": duration,
                "findings": self.findings, "changes": self.changes or [], "report": report,
                "previous": self.previous, "trace": self.trace}

    # -------------------------------------------------------------- AI agent (manual tool loops)
    def _user_message(self):
        prev = (f"A previous assessment of this host exists from {self.previous['started_at']} "
                f"(checks run: {', '.join(self.previous['findings'].keys())})."
                if self.previous else "There is no previous assessment of this host.")
        return (f"Target (client-approved): {self.url}\n{prev}\n"
                f"Analyst request: {self.instruction or 'Run the standard reconnaissance baseline.'}")

    def _run_agent(self):
        if providers.PROVIDERS[self.provider]["kind"] == "anthropic":
            return self._run_agent_anthropic()
        return self._run_agent_openai()

    def _run_agent_anthropic(self):
        import anthropic

        client = anthropic.Anthropic()
        messages = [{"role": "user", "content": self._user_message()}]

        for _ in range(MAX_TURNS):
            response = client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                thinking={"type": "adaptive", "display": "summarized"},
                output_config={"effort": "medium"},
                system=SYSTEM_PROMPT,
                tools=_tool_schemas(),
                messages=messages,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            if response.stop_reason == "refusal":
                self._emit("note", text="Model declined this request; finishing with the rule-based planner.")
                return None

            calls = []
            for block in response.content:
                if block.type == "thinking" and getattr(block, "thinking", ""):
                    self._emit("thought", text=block.thinking[:600])
                elif block.type == "text" and block.text.strip() and response.stop_reason == "tool_use":
                    self._emit("thought", text=block.text.strip()[:600])
                elif block.type == "tool_use":
                    calls.append(block)

            if response.stop_reason != "tool_use":
                text = "\n".join(b.text for b in response.content if b.type == "text").strip()
                return text or None

            messages.append({"role": "assistant", "content": response.content})
            results = []
            for call in calls:
                args = call.input if isinstance(call.input, dict) else json.loads(call.input or "{}")
                out = self._run_tool(call.name, args, reason="chosen by agent")
                results.append({"type": "tool_result", "tool_use_id": call.id,
                                "content": json.dumps(out, default=str)[:12000],
                                "is_error": isinstance(out, dict) and "error" in out})
            messages.append({"role": "user", "content": results})
        self._emit("note", text="Agent hit the step limit; writing the report from collected data.")
        return None

    def _run_agent_openai(self):
        """Same loop for any OpenAI-compatible Chat Completions API (Groq, Gemini, xAI, Ollama)."""
        cfg = providers.PROVIDERS[self.provider]
        url = cfg["base_url"].rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {providers.api_key(self.provider) or 'none'}",
                   "Content-Type": "application/json"}
        tools = [{"type": "function",
                  "function": {"name": s["name"], "description": s["description"],
                               "parameters": s["input_schema"]}} for s in _tool_schemas()]
        messages = [{"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": self._user_message()}]
        # Local models on a laptop CPU can take minutes per turn.
        timeout = 600 if self.provider == "ollama" else 120
        nudged = False

        def post():
            # Free tiers rate-limit by tokens per minute; wait as told and retry a few times.
            for attempt in range(4):
                r = requests.post(url, headers=headers, timeout=timeout, json={
                    "model": self.model, "messages": messages, "tools": tools,
                    "tool_choice": "auto", "temperature": 0.2, "max_tokens": 4096})
                if r.status_code != 429 or attempt == 3:
                    return r
                try:
                    wait = float(r.headers.get("retry-after", "")) + 1
                except ValueError:
                    wait = 10 * (attempt + 1)
                wait = min(wait, 60)
                self._emit("note", text=f"{cfg['label']} rate limit reached; waiting {wait:.0f} s and retrying.")
                time.sleep(wait)
            return r

        for _ in range(MAX_TURNS):
            r = post()
            if r.status_code != 200:
                raise RuntimeError(f"{cfg['label']} returned HTTP {r.status_code}: {r.text[:200]}")
            msg = r.json()["choices"][0]["message"]
            calls = msg.get("tool_calls") or []
            text = (msg.get("content") or "").strip()

            if not calls:
                if not self.findings and not nudged:
                    # Some models answer without running anything (e.g. wrongly decline an
                    # approved target). Remind once; if they still don't, fall back to rules.
                    nudged = True
                    self._emit("note", text="Model answered without running any checks; reminding it "
                                            "the target is approved.")
                    messages += [{"role": "assistant", "content": msg.get("content") or ""},
                                 {"role": "user", "content": "The target is approved and has passed the "
                                  "scope guardrail. Run the checks with the tools, then write the report."}]
                    continue
                return (text or None) if self.findings else None
            if text:
                self._emit("thought", text=text[:600])

            messages.append({"role": "assistant", "content": msg.get("content") or "",
                             "tool_calls": calls})
            for call in calls:
                fn = call.get("function", {})
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("arguments must be a JSON object")
                except ValueError as e:  # weaker models sometimes emit malformed JSON
                    out = {"error": "BAD_ARGUMENTS", "detail": str(e)[:200]}
                else:
                    if fn.get("name") in TOOLS or fn.get("name") == "compare_with_previous_scan":
                        out = self._run_tool(fn["name"], args, reason="chosen by agent")
                    else:
                        out = {"error": "UNKNOWN_TOOL", "detail": f"No tool named {fn.get('name')!r}"}
                # Smaller cap than the Claude path keeps free-tier token budgets in reach; full
                # results are still stored in findings and shown in the app.
                messages.append({"role": "tool", "tool_call_id": call.get("id"), "name": fn.get("name"),
                                 "content": json.dumps(out, default=str)[:4000]})
        self._emit("note", text="Agent hit the step limit; writing the report from collected data.")
        return None

    # -------------------------------------------------------------- deterministic fallback
    def _run_rules(self):
        want = set(TOOLS)
        q = self.instruction.lower()
        if q and any(w in q for w in ("chatbot", "chat bot", "assistant", "ai agent")):
            want = {"check_accessibility", "detect_chatbot", "discover_public_endpoints"}
        acc = self.findings.get("check_accessibility") or self._run_tool(
            "check_accessibility", {"url": self.url}, "baseline: is the site up?")
        if not acc.get("reachable"):
            self._run_tool("dns_lookup", {"url": self.url}, "site unreachable: check DNS only")
        else:
            order = ["check_tls_certificate", "inspect_http_headers", "discover_public_endpoints",
                     "detect_chatbot", "check_mobile_access", "dns_lookup"]
            for name in order:
                if name not in want or name in self.findings:
                    continue
                if name == "check_tls_certificate" and not acc.get("uses_https") \
                        and not self.url.startswith("https://"):
                    self._emit("skip", tool=name, label=TOOL_LABELS[name], reason="site does not serve HTTPS")
                    self.findings[name] = {"https_available": False, "note": "site served over plain HTTP"}
                    continue
                self._run_tool(name, {"url": self.url}, "standard baseline check")
        if self.previous:
            self._run_tool("compare_with_previous_scan", {}, "previous assessment exists")
        return template_report(self.url, self.findings, self.changes, self.previous)


def template_report(url, f, changes, previous):
    acc, tls = f.get("check_accessibility", {}), f.get("check_tls_certificate", {})
    hdr, ep = f.get("inspect_http_headers", {}), f.get("discover_public_endpoints", {})
    bot, mob, dns = f.get("detect_chatbot", {}), f.get("check_mobile_access", {}), f.get("dns_lookup", {})
    rows = []
    if acc:
        rows.append(("Accessibility", "Reachable" if acc.get("reachable") else "Unreachable",
                     f"HTTP {acc.get('status_code')} in {acc.get('response_time_ms')} ms → {acc.get('final_url')}"))
    if tls:
        rows.append(("HTTPS / TLS", "Valid certificate" if tls.get("certificate_valid") else "No valid HTTPS",
                     f"{tls.get('issuer')}, expires {tls.get('valid_until')} ({tls.get('days_until_expiry')} days)"
                     if tls.get("certificate_valid") else tls.get("note") or tls.get("error", "")))
    if hdr:
        rows.append(("HTTP headers", f"{len(hdr.get('security_headers_present', []))}/6 security headers",
                     f"Server: {hdr.get('server') or 'hidden'}; missing: "
                     f"{', '.join(hdr.get('security_headers_missing', [])) or 'none'}"))
    if ep:
        rows.append(("Public endpoints", f"{ep.get('total_public_paths', 0)} public paths",
                     ", ".join(list(ep.get("common_paths_found", {}).keys())[:6]) or "no common paths"))
    if bot:
        rows.append(("Chatbot", "Detected" if bot.get("chatbot_detected") else "None found",
                     ", ".join(bot.get("vendors", {}).keys()) or ", ".join(bot.get("generic_indicators", [])) or "-"))
    if mob:
        rows.append(("Mobile", "Accessible" if mob.get("mobile_accessible") else "Blocked/failed",
                     "mobile-optimized" if mob.get("mobile_optimized") else "no viewport meta"))
    if dns:
        rows.append(("DNS", ", ".join(dns.get("ipv4", [])) or "unresolved", dns.get("reverse_dns") or "-"))

    out = [f"## Executive summary",
           f"- Target **{url}** is {'reachable' if acc.get('reachable') else 'not reachable'}.",
           f"- Chatbot / AI assistant: **{'present' if bot.get('chatbot_detected') else 'not detected'}**."
           if bot else "- Chatbot check not run.",
           f"- {ep.get('total_public_paths', 0)} public pages/endpoints identified." if ep else "",
           "", "## Findings", "| Check | Result | Note |", "|---|---|---|"]
    out += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    out += ["", "## Changes since last assessment"]
    if not previous:
        out.append("First assessment for this target.")
    elif not changes:
        out.append(f"No changes since {previous['started_at']}.")
    else:
        out += [f"- **[{c['severity'].upper()}] {c['area']}**: {c['summary']}" for c in changes]
    blocked = sorted({v.get("redirect_blocked_out_of_scope") for v in [acc, hdr, mob.get("desktop", {}),
                      mob.get("mobile", {})] if isinstance(v, dict) and v.get("redirect_blocked_out_of_scope")})
    out += ["", "## Suggested analyst follow-ups",
            *[f"- The site redirects to **{b}**, which is not on the approved list, so it was not "
              f"followed. Confirm with the client whether it should be in scope." for b in blocked],
            "- Manually verify access via Tor, VPN and foreign IP addresses (not automated in this MVP).",
            "- Scope any newly discovered pages or chatbots for the next test phase.",
            "", "## Coverage", ", ".join(TOOL_LABELS.get(k, k) for k in f) + "."]
    return "\n".join(line for line in out if line is not None)
