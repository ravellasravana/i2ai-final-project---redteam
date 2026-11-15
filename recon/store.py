"""SQLite history of assessments, plus change detection between two scans."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_FILE = Path(__file__).resolve().parent.parent / "data" / "recon_history.db"


def _conn():
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_FILE)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS scans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        host TEXT, url TEXT, started_at TEXT, duration_s REAL, mode TEXT,
        instruction TEXT, findings TEXT, trace TEXT, report TEXT, changes TEXT)""")
    return c


def save_scan(host, url, started_at, duration_s, mode, instruction, findings, trace, report, changes) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO scans (host, url, started_at, duration_s, mode, instruction, findings, trace, report, changes)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (host, url, started_at, duration_s, mode, instruction, json.dumps(findings, default=str),
             json.dumps(trace, default=str), report, json.dumps(changes, default=str)))
        return cur.lastrowid


def _row(r):
    if r is None:
        return None
    d = dict(r)
    for k in ("findings", "trace", "changes"):
        d[k] = json.loads(d[k] or "null")
    return d


def latest_scan(host, before_id=None):
    with _conn() as c:
        if before_id:
            r = c.execute("SELECT * FROM scans WHERE host=? AND id<? ORDER BY id DESC LIMIT 1",
                          (host, before_id)).fetchone()
        else:
            r = c.execute("SELECT * FROM scans WHERE host=? ORDER BY id DESC LIMIT 1", (host,)).fetchone()
    return _row(r)


def list_scans(host=None):
    with _conn() as c:
        q = "SELECT id, host, url, started_at, duration_s, mode FROM scans"
        rows = c.execute(q + (" WHERE host=? ORDER BY id DESC" if host else " ORDER BY id DESC"),
                         (host,) if host else ()).fetchall()
    return [dict(r) for r in rows]


def get_scan(scan_id):
    with _conn() as c:
        return _row(c.execute("SELECT * FROM scans WHERE id=?", (scan_id,)).fetchone())


def delete_history(host):
    with _conn() as c:
        c.execute("DELETE FROM scans WHERE host=?", (host,))


# ---------------------------------------------------------------- change detection

def _fingerprint(f: dict) -> dict:
    """Reduce raw findings to the facts worth comparing between assessments."""
    acc, tls = f.get("check_accessibility") or {}, f.get("check_tls_certificate") or {}
    hdr, ep = f.get("inspect_http_headers") or {}, f.get("discover_public_endpoints") or {}
    bot, mob = f.get("detect_chatbot") or {}, f.get("check_mobile_access") or {}
    dns = f.get("dns_lookup") or {}
    fp = {}
    if acc:
        fp["Reachable"] = acc.get("reachable")
        fp["HTTP status"] = acc.get("status_code")
        fp["Landing URL"] = acc.get("final_url")
    if tls:
        fp["HTTPS available"] = tls.get("https_available")
        fp["Certificate issuer"] = tls.get("issuer")
        fp["Certificate expiry"] = tls.get("valid_until")
        fp["TLS version"] = tls.get("tls_version")
    if hdr:
        fp["Server banner"] = hdr.get("server")
        fp["Security headers"] = set(hdr.get("security_headers_present") or [])
        fp["CDN / WAF"] = hdr.get("cdn_or_waf")
    if ep:
        fp["Public pages"] = set(ep.get("all_public_paths") or [])
        fp["Forms on homepage"] = set(ep.get("forms_on_homepage") or [])
    if bot:
        fp["Chatbot present"] = bot.get("chatbot_detected")
        fp["Chatbot vendors"] = set((bot.get("vendors") or {}).keys())
    if mob:
        fp["Mobile accessible"] = mob.get("mobile_accessible")
        fp["Separate mobile site"] = mob.get("separate_mobile_site")
    if dns:
        fp["IP addresses"] = set(dns.get("ipv4") or [])
    return fp


HIGH = {"Chatbot present", "Chatbot vendors", "Reachable", "HTTPS available", "Forms on homepage"}
MEDIUM = {"Public pages", "Certificate issuer", "Security headers", "Landing URL", "Mobile accessible", "CDN / WAF"}


def diff_findings(old: dict, new: dict) -> list[dict]:
    """List of changes between two findings dicts (only fields checked in both scans)."""
    a, b = _fingerprint(old or {}), _fingerprint(new or {})
    changes = []
    for key in b:
        if key not in a or a[key] == b[key]:
            continue
        before, after = a[key], b[key]
        sev = "high" if key in HIGH else "medium" if key in MEDIUM else "low"
        if isinstance(after, set):
            added, removed = sorted(after - before), sorted(before - after)
            parts = []
            if added:
                parts.append("added: " + ", ".join(map(str, added)))
            if removed:
                parts.append("removed: " + ", ".join(map(str, removed)))
            changes.append({"area": key, "severity": sev, "summary": "; ".join(parts),
                            "added": added, "removed": removed})
        else:
            changes.append({"area": key, "severity": sev, "summary": f"{before} → {after}",
                            "before": before, "after": after})
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(changes, key=lambda c: order[c["severity"]])


def now_iso():
    return datetime.now().isoformat(timespec="seconds")
