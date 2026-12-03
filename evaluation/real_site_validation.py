"""Validation on the client's real bank sites (board card "Validate on Additional Bank Sites").

For each client-requested host on the approved-target list, all seven passive checks run 3 times
(rule-based checklist mode, so no model quota is used and nothing is written to the app history).

  - Consistency: is each fact identical across the 3 runs?
  - Accuracy: selected facts are re-measured with an independent, minimal implementation
    (plain requests / ssl / socket / robots.txt parsing) and compared with the tool's value.
    Chatbot presence was checked separately in a real browser (rendered page, see the .md notes),
    because the tool only reads static HTML.

Only passive, normal-visitor requests are made (same as the app): page loads, robots.txt, sitemap,
TLS handshake, DNS. The scope guardrail stays on for every request, including redirects.

Run:  .venv\\Scripts\\python.exe -m evaluation.real_site_validation
"""
import socket
import ssl
import time
from datetime import date
from urllib.parse import urljoin, urlparse

import certifi
import requests

from recon.scope import OutOfScopeError, assert_in_scope
from recon.tools import DESKTOP_UA, SECURITY_HEADERS, TOOLS

from .common import save_json, save_text
from .verify_mock import extract_facts

TARGETS = {
    "Somerset Trust": "https://www.somersettrust.com",
    "Wintrust": "https://www.wintrust.com",
}
RUNS = 3
PAUSE_S = 5

# Rendered-page chatbot check, done by hand in a real browser (2026-12-02, non-essential cookies rejected).
BROWSER_CHATBOT = {
    "Somerset Trust": "Glia chat confirmed: Glia/SaleMove scripts loaded and a visible \"Let's talk!\" button. "
                      "Agrees with the tool (Glia).",
    "Wintrust": "No chat widget, chat iframe or chat-vendor script in the rendered page after load. "
                "Agrees with the tool (none).",
}


def run_all(url):
    return {name: fn(url) for name, fn in TOOLS.items()}


def independent(url):
    """Minimal re-measurement of selected facts, separate from recon/tools.py."""
    out = {}
    host = urlparse(url).hostname
    # Final page: follow redirects only while they stay in scope.
    r, cur = None, url
    for _ in range(6):
        assert_in_scope(cur)
        r = requests.get(cur, headers={"User-Agent": DESKTOP_UA}, timeout=10, allow_redirects=False)
        if r.is_redirect and r.headers.get("location"):
            nxt = urljoin(cur, r.headers["location"])
            try:
                assert_in_scope(nxt)
            except OutOfScopeError:
                break
            cur = nxt
            continue
        break
    h = {k.lower(): v for k, v in r.headers.items()}
    out["reachable"] = r.status_code < 500
    out["status_code"] = r.status_code
    out["uses_https"] = cur.startswith("https://")
    out["server"] = h.get("server")
    out["security_headers_present"] = sorted(x for x in SECURITY_HEADERS if x in h)
    # TLS handshake with certificate verification.
    try:
        ctx = ssl.create_default_context(cafile=certifi.where())
        with socket.create_connection((host, 443), timeout=10) as s, ctx.wrap_socket(s, server_hostname=host):
            out["https_available"] = True
    except (OSError, ssl.SSLError):
        out["https_available"] = False
    # DNS.
    out["ipv4"] = sorted({a[4][0] for a in socket.getaddrinfo(host, 443, socket.AF_INET)})
    # robots.txt Disallow lines (all user agents).
    try:
        rb = requests.get(urljoin(url + "/", "robots.txt"), headers={"User-Agent": DESKTOP_UA}, timeout=10)
        lines = rb.text.splitlines() if rb.status_code == 200 else []
        out["robots_disallow"] = sorted({ln.split(":", 1)[1].strip() for ln in lines
                                         if ln.lower().startswith("disallow:") and ln.split(":", 1)[1].strip()})
    except requests.RequestException:
        out["robots_disallow"] = None
    return out


def agrees(fact, tool, ind):
    if fact == "ipv4":  # CDNs rotate addresses: agree if the sets overlap
        return bool(set(tool or []) & set(ind or []))
    if fact == "robots_disallow":  # the tool may cap the list; agree if the tool's entries are a subset
        return ind is not None and set(tool or []) <= set(ind)
    return tool == ind


def main():
    report = {"date": date.today().isoformat(), "runs_per_site": RUNS, "sites": {}}
    for name, url in TARGETS.items():
        runs = []
        for i in range(RUNS):
            raw = run_all(url)
            runs.append({"facts": extract_facts(raw), "errors": {k: v["error"] for k, v in raw.items()
                                                                 if isinstance(v, dict) and "error" in v}})
            if i < RUNS - 1:
                time.sleep(PAUSE_S)
        facts = runs[0]["facts"]
        consistent = {f: all(r["facts"][f] == facts[f] for r in runs) for f in facts}
        ind = independent(url)
        cross = {f: {"tool": facts[f], "independent": ind[f], "agree": agrees(f, facts[f], ind[f])} for f in ind}
        report["sites"][name] = {"url": url, "facts": facts, "consistent": consistent, "cross_check": cross,
                                 "errors": [r["errors"] for r in runs],
                                 "varying": {f: [r["facts"][f] for r in runs] for f, ok in consistent.items() if not ok}}
    save_json("real_site_validation.json", report)

    md = ["# Validation on the client's bank sites", "",
          f"Date: {report['date']}. Checklist mode (no model), {RUNS} runs per site, {PAUSE_S} s apart. "
          "Passive, normal-visitor requests only; scope guardrail on.", ""]
    for name, s in report["sites"].items():
        n_cons = sum(s["consistent"].values())
        n_x = sum(v["agree"] for v in s["cross_check"].values())
        md += [f"## {name} ({s['url']})", "",
               f"- **Consistency:** {n_cons}/{len(s['consistent'])} facts identical across {RUNS} runs"
               + (f"; varied: {', '.join(s['varying'])}" if s["varying"] else ""),
               f"- **Independent cross-check:** {n_x}/{len(s['cross_check'])} facts agree",
               f"- **Chatbot in a real browser:** {BROWSER_CHATBOT[name]}", "",
               "| Fact | Tool | Independent | Agree |", "|---|---|---|---|"]
        md += [f"| {f} | {v['tool']} | {v['independent']} | {'yes' if v['agree'] else '**no**'} |"
               for f, v in s["cross_check"].items()]
        md += ["", "| Other facts (tool) | Value | Same in all runs |", "|---|---|---|"]
        md += [f"| {f} | {v} | {'yes' if s['consistent'][f] else '**no**'} |"
               for f, v in s["facts"].items() if f not in s["cross_check"]]
        errs = [e for e in s["errors"] if e]
        if errs:
            md += ["", f"Tool errors: {errs}"]
        md.append("")
    save_text("real_site_validation.md", "\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
