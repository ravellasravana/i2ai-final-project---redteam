"""Task 6: verify the custom agent tools are registered and execute through the agent's tool path.

Offline part (no API key needed):
  1. Build the exact tool list sent to Claude (agent._tool_schemas) and check each entry has a
     name, a description that states input / returns / constraints, and a strict input schema.
  2. Call every tool through ReconRun._run_tool, the same function the agent loop uses for
     model-requested calls, against the mock bank, and record a short result summary.
  3. Call one tool with an off-list URL to show the scope check happens inside the tool path.

Live part (needs a configured provider, see recon/providers.py): pass --live to also send one real
request to the model with these tools and record which tools it chose to call.

Run:  .venv\\Scripts\\python.exe -m evaluation.check_tools [--live [--provider groq] [--model NAME]]
"""
import argparse
import time

from recon import agent, providers
from recon.tools import TOOLS

from .common import MOCK_URL, ROOT, ensure_mock, mock_release, save_json, save_text


def check_schemas():
    rows = []
    for s in agent._tool_schemas():
        d = s["description"]
        takes_url = "url" in s["input_schema"].get("properties", {})
        rows.append({
            "name": s["name"],
            "custom_tool": s["name"] in TOOLS or s["name"] == "compare_with_previous_scan",
            "has_description": bool(d),
            "states_input": ("Input:" in d) if takes_url else True,
            "states_returns": ("Returns:" in d) if takes_url else True,
            "states_constraints": ("refused" in d or "OUT_OF_SCOPE" in d) if takes_url else True,
            "strict_schema": s.get("strict") is True
                             and s["input_schema"].get("additionalProperties") is False,
            "description_chars": len(d),
        })
    return rows


def summarize(name, r):
    if not isinstance(r, dict):
        return str(r)[:120]
    if "error" in r and "https_available" not in r:
        return f"error: {r['error']}"
    picks = {
        "check_accessibility": lambda: f"reachable={r.get('reachable')} status={r.get('status_code')}",
        "check_tls_certificate": lambda: f"https_available={r.get('https_available')} "
                                         "(correct: the mock bank serves plain HTTP only)",
        "inspect_http_headers": lambda: f"server={r.get('server')} "
                                        f"present={len(r.get('security_headers_present', []))}/6",
        "discover_public_endpoints": lambda: f"{r.get('total_public_paths')} public paths",
        "detect_chatbot": lambda: f"chatbot_detected={r.get('chatbot_detected')} "
                                  f"vendors={list(r.get('vendors', {}))}",
        "check_mobile_access": lambda: f"mobile_accessible={r.get('mobile_accessible')} "
                                       f"optimized={r.get('mobile_optimized')}",
        "dns_lookup": lambda: f"ipv4={r.get('ipv4')}",
    }
    return picks.get(name, lambda: str(r)[:120])()


def execute_offline():
    run = agent.ReconRun(MOCK_URL, use_ai=False)
    run._t0 = time.perf_counter()
    rows = []
    for name in TOOLS:
        out = run._run_tool(name, {"url": MOCK_URL}, reason="registration check")
        # A TLS "error" against the plain-HTTP mock is a valid finding (https_available=False).
        ok = "error" not in out or out.get("https_available") is False
        rows.append({"tool": name, "ok": ok, "summary": summarize(name, out)})
    out = run._run_tool("detect_chatbot", {"url": "https://google.com"}, reason="scope check")
    rows.append({"tool": "detect_chatbot (off-list url)", "ok": out.get("error") == "OUT_OF_SCOPE",
                 "summary": f"error={out.get('error')} (expected OUT_OF_SCOPE)"})
    return rows


def execute_live(request, provider=None, model=None):
    provider = provider or providers.default_provider()
    if not providers.is_configured(provider):
        keys = " or ".join(providers.PROVIDERS[provider]["key_env"])
        return {"skipped": f"{keys} not set"}
    run = agent.ReconRun(MOCK_URL, instruction=request, use_ai=True, provider=provider, model=model)
    result = run.run()
    calls = [e["tool"] for e in result["trace"] if e["kind"] in ("tool", "blocked")]
    return {"mode": result["mode"], "request": request, "tools_called_in_order": calls,
            "distinct_tools": sorted(set(calls)), "duration_s": result["duration_s"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="also run one real Claude request")
    ap.add_argument("--request", default="Has the client added a chatbot or new account-opening pages?")
    ap.add_argument("--provider", choices=list(providers.PROVIDERS), help="default: RECON_PROVIDER or anthropic")
    ap.add_argument("--model", help="default: the provider's default model")
    args = ap.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass

    ensure_mock()
    schemas = check_schemas()
    with mock_release(2):
        executed = execute_offline()
        live = (execute_live(args.request, args.provider, args.model) if args.live
                else {"skipped": "run with --live"})

    custom = [s for s in schemas if s["custom_tool"]]
    all_ok = all(all(v for k, v in s.items() if k.startswith(("has_", "states_", "strict"))) for s in schemas)
    result = {"registered_tools": len(schemas), "custom_tools": len(custom),
              "meets_five_tool_requirement": len(custom) >= 5, "all_descriptions_complete": all_ok,
              "schemas": schemas, "offline_execution": executed, "live_agent_run": live}
    save_json("tool_registration.json", result)

    md = ["# Tool registration check", "",
          f"- Tools registered with Claude: **{len(schemas)}** ({len(custom)} custom project tools)",
          f"- At least five custom tools: **{'yes' if len(custom) >= 5 else 'NO'}**",
          f"- Every description states input, returns and constraints; every schema strict: "
          f"**{'yes' if all_ok else 'NO'}**", "",
          "## Execution through the agent's tool path (mock bank, release 2)", "",
          "| Tool | OK | Result |", "|---|---|---|"]
    md += [f"| `{r['tool']}` | {'yes' if r['ok'] else 'NO'} | {r['summary']} |" for r in executed]
    md += ["", "## Live Claude run", ""]
    if "skipped" in live:
        md.append(f"Skipped: {live['skipped']}.")
    else:
        md += [f"- Mode: {live['mode']}", f"- Request: {live['request']}",
               f"- Tools Claude called, in order: {', '.join(live['tools_called_in_order'])}",
               f"- Run time: {live['duration_s']} s"]
    save_text("tool_registration.md", "\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
