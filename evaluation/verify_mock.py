"""Task 9: check the mock bank releases produce the findings they are designed to produce.

For each release, every tool runs against the mock bank and selected facts are compared with
evaluation/expected_findings.json (written from the mock's source code). Then the release 1 to
release 2 change detection is compared with the expected change list.

Run:  .venv\\Scripts\\python.exe -m evaluation.verify_mock
"""
import json

from recon import store
from recon.tools import TOOLS

from .common import MOCK_URL, ROOT, ensure_mock, mock_release, save_json, save_text

EXPECTED = json.loads((ROOT / "evaluation" / "expected_findings.json").read_text(encoding="utf-8"))


def run_all_tools():
    return {name: fn(MOCK_URL) for name, fn in TOOLS.items()}


def extract_facts(f):
    """Pull the comparable facts out of raw tool output (same names as expected_findings.json)."""
    acc, tls, hdr = f["check_accessibility"], f["check_tls_certificate"], f["inspect_http_headers"]
    ep, bot, mob, dns = (f["discover_public_endpoints"], f["detect_chatbot"],
                         f["check_mobile_access"], f["dns_lookup"])
    return {
        "reachable": acc.get("reachable"),
        "status_code": acc.get("status_code"),
        "uses_https": acc.get("uses_https"),
        "https_available": tls.get("https_available"),
        "server": hdr.get("server"),
        "security_headers_present": sorted(hdr.get("security_headers_present", [])),
        "cookies_set": sorted(hdr.get("cookies_set", [])),
        "cdn_or_waf": hdr.get("cdn_or_waf"),
        "robots_disallow": sorted(ep.get("robots_disallow", [])),
        "all_public_paths": sorted(ep.get("all_public_paths", [])),
        "common_paths_found": sorted(ep.get("common_paths_found", {})),
        "forms_on_homepage": sorted(ep.get("forms_on_homepage", [])),
        "chatbot_detected": bot.get("chatbot_detected"),
        "chatbot_vendors": sorted(bot.get("vendors", {})),
        "mobile_accessible": mob.get("mobile_accessible"),
        "mobile_optimized": mob.get("mobile_optimized"),
        "separate_mobile_site": mob.get("separate_mobile_site"),
        "app_store_links": mob.get("mobile", {}).get("app_store_links"),
        "ipv4": sorted(dns.get("ipv4", [])),
    }


def compare(expected, actual):
    rows = []
    for key, exp in expected.items():
        act = actual.get(key)
        exp_cmp = sorted(exp) if isinstance(exp, list) else exp
        rows.append({"fact": key, "expected": exp, "actual": act, "match": exp_cmp == act})
    return rows


def main():
    ensure_mock()
    raw, report = {}, {}
    for rel in ("1", "2"):
        with mock_release(int(rel)):
            raw[rel] = run_all_tools()
        report[rel] = compare(EXPECTED["releases"][rel]["facts"], extract_facts(raw[rel]))

    changes = store.diff_findings(raw["1"], raw["2"])
    got = sorted((c["area"], c["severity"]) for c in changes)
    want = sorted((c["area"], c["severity"]) for c in EXPECTED["expected_changes_1_to_2"])
    change_rows = {"expected": want, "detected": got, "match": got == want,
                   "missed": sorted(set(want) - set(got)), "unexpected": sorted(set(got) - set(want)),
                   "detail": changes}

    total = sum(len(v) for v in report.values())
    matched = sum(r["match"] for v in report.values() for r in v)
    save_json("mock_verification.json", {"facts_checked": total, "facts_matched": matched,
                                         "releases": report, "change_detection": change_rows,
                                         "raw_findings": raw})

    md = ["# Mock bank verification", "",
          f"**{matched}/{total}** expected facts matched across releases 1 and 2. "
          f"Change detection matched the expected list: **{'yes' if change_rows['match'] else 'NO'}**.", ""]
    for rel, rows in report.items():
        md += [f"## Release {rel}", "", "| Fact | Expected | Actual | Match |", "|---|---|---|---|"]
        md += [f"| {r['fact']} | {r['expected']} | {r['actual']} | {'yes' if r['match'] else '**NO**'} |"
               for r in rows]
        md.append("")
    md += ["## Change detection, release 1 to 2", "", "| Area | Severity | Summary |", "|---|---|---|"]
    md += [f"| {c['area']} | {c['severity']} | {c['summary']} |" for c in changes]
    if change_rows["missed"] or change_rows["unexpected"]:
        md += ["", f"Missed: {change_rows['missed']}", f"Unexpected: {change_rows['unexpected']}"]
    save_text("mock_verification.md", "\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
