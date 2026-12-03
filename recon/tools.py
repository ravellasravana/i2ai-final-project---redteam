"""Passive reconnaissance checks.

Every check only performs ordinary, low-volume requests a normal visitor would make
(page loads, robots.txt, sitemap.xml, TLS handshake, DNS lookup). Nothing here
attempts authentication, fuzzing, exploitation or high-rate scanning.
"""
import re
import socket
import ssl
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import certifi
import requests

from .scope import OutOfScopeError, assert_in_scope, normalize_url

TIMEOUT = 8
DESKTOP_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/128.0 Safari/537.36 ReconAssistant/0.1")
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1 ReconAssistant/0.1")

SECURITY_HEADERS = [
    "strict-transport-security", "content-security-policy", "x-frame-options",
    "x-content-type-options", "referrer-policy", "permissions-policy",
]

# Public, well-known paths a visitor might open. Kept short on purpose.
COMMON_PATHS = [
    "/login", "/signin", "/open-account", "/support", "/contact", "/help",
    "/careers", "/privacy", "/.well-known/security.txt", "/api",
]

CHATBOT_SIGNATURES = {
    "Intercom": [r"widget\.intercom\.io", r"intercomSettings"],
    "Drift": [r"js\.driftt\.com", r"drift\.load"],
    "Zendesk": [r"static\.zdassets\.com", r"zE\("],
    "LivePerson": [r"lpsnmedia\.net", r"liveperson"],
    "LiveChat": [r"cdn\.livechatinc\.com"],
    "HubSpot Chat": [r"js\.usemessages\.com", r"js\.hs-scripts\.com"],
    "Ada": [r"static\.ada\.support", r"adaEmbed"],
    "Kore.ai": [r"kore\.ai", r"korebot"],
    "Salesforce Embedded Service": [r"embeddedservice", r"esw\.min\.js"],
    "Freshchat": [r"wchat\.freshchat\.com"],
    "Tidio": [r"code\.tidio\.co"],
    "Crisp": [r"client\.crisp\.chat"],
    "Tawk.to": [r"embed\.tawk\.to"],
    "Google Dialogflow": [r"df-messenger", r"dialogflow"],
    "IBM watsonx Assistant": [r"watsonAssistantChatOptions", r"web-chat\.global\.assistant\.watson"],
    "Microsoft Bot Framework": [r"botframework", r"webchat\.botframework\.com"],
    "Nuance / Microsoft Nuance": [r"nuance\.com", r"inqChatLaunch"],
    "Botpress": [r"botpress"],
    # Vendors common at banks and credit unions
    "Glia": [r"api\.glia\.com", r"salemove"],
    "interface.ai": [r"interface\.ai"],
    "Kasisto (KAI)": [r"kasisto"],
    "Posh": [r"posh\.ai", r"poshdevelopment"],
    "Eltropy": [r"eltropy"],
    "Boost.ai": [r"boost\.ai"],
    "Genesys": [r"genesys(cloud)?\.com/.*messenger", r"Genesys\(", r"apps\.mypurecloud"],
    "eGain": [r"egain\.cloud", r"egain\.net"],
    "Five9": [r"five9\.com"],
    "Talkdesk": [r"talkdeskapp", r"talkdesk\.com"],
    "Verint / Next IT": [r"verint\.com", r"nextit\.com"],
}
GENERIC_CHAT_HINTS = [r"chat-?widget", r"chatbot", r"virtual[ -]assistant", r"live[ -]chat",
                      r"ask[ -]?(our|an)?[ -]?assistant"]


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.scripts, self.forms, self.meta = [], [], [], {}
        self.title, self._in_title = "", False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "script" and a.get("src"):
            self.scripts.append(a["src"])
        elif tag == "form":
            self.forms.append(a.get("action") or "")
        elif tag == "meta" and a.get("name"):
            self.meta[a["name"].lower()] = a.get("content", "")
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data.strip()


MAX_REDIRECTS = 10


def _get(url, ua=DESKTOP_UA, **kw):
    """GET that follows redirects one hop at a time and scope-checks every hop.

    requests' own redirect handling would follow an approved site's redirect to any domain, so
    redirects are followed manually here. If a hop points to a host that is not approved, it is
    not requested: the redirect response itself is returned, with the refused destination in
    `response.blocked_redirect`. `response.history` and `response.url` work as usual."""
    history = []
    for _ in range(MAX_REDIRECTS + 1):
        r = requests.get(url, headers={"User-Agent": ua}, timeout=TIMEOUT, allow_redirects=False, **kw)
        r.blocked_redirect = None
        if not r.is_redirect:
            break
        target = urljoin(r.url, r.headers["Location"])
        try:
            assert_in_scope(target)
        except OutOfScopeError:
            r.blocked_redirect = target
            break
        history.append(r)
        url = target
    else:
        raise requests.TooManyRedirects(f"more than {MAX_REDIRECTS} redirects")
    r.history = history
    return r


def _base(url: str) -> str:
    url = normalize_url(url)
    assert_in_scope(url)
    return url


def _parse(html: str) -> _PageParser:
    p = _PageParser()
    try:
        p.feed(html)
    except Exception:
        pass
    return p


# ---------------------------------------------------------------- checks

def check_accessibility(url: str) -> dict:
    """Is the site reachable, how fast, and where does it redirect?"""
    url = _base(url)
    attempts = [url]
    if url.startswith("https://"):
        attempts.append("http://" + url[len("https://"):])
    errors = []
    for candidate in attempts:
        try:
            start = time.perf_counter()
            r = _get(candidate)
            elapsed = round((time.perf_counter() - start) * 1000)
            page = _parse(r.text)
            return {
                "reachable": r.status_code < 500,
                "requested_url": candidate,
                "final_url": r.url,
                "status_code": r.status_code,
                "response_time_ms": elapsed,
                "redirect_chain": [h.url for h in r.history] + [r.url],
                "page_title": page.title[:120],
                "uses_https": r.url.startswith("https://"),
                "redirect_blocked_out_of_scope": r.blocked_redirect,
                "errors_on_other_schemes": errors,
            }
        except requests.RequestException as e:
            errors.append(f"{candidate}: {type(e).__name__}")
    return {"reachable": False, "requested_url": url, "errors": errors}


def check_tls_certificate(url: str) -> dict:
    """TLS certificate issuer, validity window and protocol version."""
    url = _base(url)
    host = urlparse(url).hostname
    port = urlparse(url).port or 443
    ctx = ssl.create_default_context(cafile=certifi.where())
    try:
        with socket.create_connection((host, port), timeout=TIMEOUT) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
                version = ssock.version()
    except ssl.SSLCertVerificationError as e:
        return {"https_available": True, "certificate_valid": False, "error": e.verify_message}
    except (OSError, ssl.SSLError) as e:
        return {"https_available": False, "error": f"{type(e).__name__}: {e}"[:200]}

    def _name(field):
        return {k: v for part in cert.get(field, ()) for k, v in part}

    not_after = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
    not_before = datetime.strptime(cert["notBefore"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
    days_left = (not_after - datetime.now(timezone.utc)).days
    sans = [v for k, v in cert.get("subjectAltName", ()) if k == "DNS"]
    return {
        "https_available": True,
        "certificate_valid": True,
        "tls_version": version,
        "issuer": _name("issuer").get("organizationName") or _name("issuer").get("commonName"),
        "subject": _name("subject").get("commonName"),
        "valid_from": not_before.date().isoformat(),
        "valid_until": not_after.date().isoformat(),
        "days_until_expiry": days_left,
        "expiring_soon": days_left < 30,
        "subject_alt_names": sans[:15],
        "san_count": len(sans),
    }


def inspect_http_headers(url: str) -> dict:
    """Server/technology banners and presence of common security headers."""
    url = _base(url)
    try:
        r = _get(url)
    except requests.RequestException:
        url = url.replace("https://", "http://", 1)
        r = _get(url)
    h = {k.lower(): v for k, v in r.headers.items()}
    present = [x for x in SECURITY_HEADERS if x in h]
    return {
        "final_url": r.url,
        "status_code": r.status_code,
        "server": h.get("server"),
        "x_powered_by": h.get("x-powered-by"),
        "content_type": h.get("content-type"),
        "security_headers_present": present,
        "security_headers_missing": [x for x in SECURITY_HEADERS if x not in h],
        "cookies_set": [c.name for c in r.cookies],
        "cdn_or_waf": _cdn(h),
        "redirect_blocked_out_of_scope": r.blocked_redirect,
    }


CDN_HEADERS = {"cf-ray": "Cloudflare", "x-akamai-transformed": "Akamai", "x-amz-cf-id": "AWS CloudFront",
               "x-azure-ref": "Azure Front Door", "x-sucuri-id": "Sucuri", "x-fastly-request-id": "Fastly"}


def _cdn(h: dict):
    name = next((name for key, name in CDN_HEADERS.items() if key in h), None)
    # Fastly often only shows up as "X-Served-By: cache-<pop>-..." (found on a client site in validation).
    if not name and h.get("x-served-by", "").startswith("cache-"):
        name = "Fastly"
    return name


def discover_public_endpoints(url: str) -> dict:
    """Public pages from the homepage, robots.txt, sitemap.xml and a short list of common paths."""
    url = _base(url)
    try:
        home = _get(url)
    except requests.RequestException:
        url = url.replace("https://", "http://", 1)
        home = _get(url)
    origin = f"{urlparse(home.url).scheme}://{urlparse(home.url).netloc}"
    host = urlparse(home.url).hostname
    page = _parse(home.text)

    internal = set()
    for href in page.links:
        full = urljoin(home.url, href)
        p = urlparse(full)
        if p.scheme in ("http", "https") and p.hostname == host:
            internal.add(p.path or "/")

    robots_disallow, sitemap_urls = [], []
    try:
        rb = _get(origin + "/robots.txt")
        if rb.status_code == 200 and "text" in rb.headers.get("content-type", "text"):
            for line in rb.text.splitlines():
                if line.lower().startswith("disallow:"):
                    v = line.split(":", 1)[1].strip()
                    if v:
                        robots_disallow.append(v)
                elif line.lower().startswith("sitemap:"):
                    sitemap_urls.append(line.split(":", 1)[1].strip())
    except requests.RequestException:
        pass

    sitemap_pages = []
    for sm in (sitemap_urls or [origin + "/sitemap.xml"])[:2]:
        try:
            s = _get(sm)
            if s.status_code == 200:
                for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", s.text)[:200]:
                    if urlparse(loc).hostname == host:
                        sitemap_pages.append(urlparse(loc).path or "/")
        except requests.RequestException:
            pass

    common_found = {}
    for path in COMMON_PATHS:
        try:
            r = requests.get(origin + path, headers={"User-Agent": DESKTOP_UA},
                             timeout=TIMEOUT, allow_redirects=False)
            if r.status_code < 400:
                common_found[path] = r.status_code
        except requests.RequestException:
            pass
        time.sleep(0.1)  # stay polite

    all_paths = sorted(internal | set(sitemap_pages) | set(common_found))
    return {
        "origin": origin,
        "homepage_links": sorted(internal)[:100],
        "robots_disallow": robots_disallow[:50],
        "sitemap_pages": sorted(set(sitemap_pages))[:100],
        "common_paths_found": common_found,
        "forms_on_homepage": [f or "(same page)" for f in page.forms],
        "all_public_paths": all_paths[:200],
        "total_public_paths": len(all_paths),
    }


def detect_chatbot(url: str) -> dict:
    """Look for embedded chatbot / virtual-assistant widgets on the homepage and key pages."""
    url = _base(url)
    pages = [url]
    try:
        home = _get(url)
    except requests.RequestException:
        url = url.replace("https://", "http://", 1)
        home = _get(url)
        pages = [url]
    origin = f"{urlparse(home.url).scheme}://{urlparse(home.url).netloc}"
    for extra in ("/support", "/help", "/contact"):
        pages.append(origin + extra)

    vendors, generic_hits, scripts, scanned = {}, set(), set(), []
    for i, page_url in enumerate(pages):
        try:
            r = home if i == 0 else _get(page_url)
        except requests.RequestException:
            continue
        if r.status_code >= 400:
            continue
        scanned.append(urlparse(r.url).path or "/")
        html = r.text
        parsed = _parse(html)
        scripts.update(parsed.scripts)
        for vendor, pats in CHATBOT_SIGNATURES.items():
            for pat in pats:
                if re.search(pat, html, re.I):
                    vendors.setdefault(vendor, set()).add(urlparse(r.url).path or "/")
        for pat in GENERIC_CHAT_HINTS:
            if re.search(pat, html, re.I):
                generic_hits.add(pat.replace("\\", "").replace("[ -]", " ").replace("-?", "-"))
    found = bool(vendors) or len(generic_hits) >= 2
    return {
        "chatbot_detected": found,
        "vendors": {k: sorted(v) for k, v in vendors.items()},
        "generic_indicators": sorted(generic_hits),
        "pages_scanned": scanned,
        "third_party_scripts": sorted(s for s in scripts if urlparse(s).netloc)[:30],
        "confidence": "high" if vendors else ("medium" if found else "low"),
    }


def check_mobile_access(url: str) -> dict:
    """Compare what a phone vs a desktop browser gets (redirects, blocking, viewport)."""
    url = _base(url)
    out = {}
    for label, ua in (("desktop", DESKTOP_UA), ("mobile", MOBILE_UA)):
        try:
            r = _get(url, ua=ua)
        except requests.RequestException:
            try:
                r = _get(url.replace("https://", "http://", 1), ua=ua)
            except requests.RequestException as e:
                out[label] = {"error": type(e).__name__}
                continue
        page = _parse(r.text)
        out[label] = {"status_code": r.status_code, "final_url": r.url,
                      "bytes": len(r.content), "has_viewport_meta": "viewport" in page.meta,
                      "redirect_blocked_out_of_scope": r.blocked_redirect,
                      "app_store_links": bool(re.search(r"apps\.apple\.com|play\.google\.com", r.text))}
    d, m = out.get("desktop", {}), out.get("mobile", {})
    out["mobile_accessible"] = m.get("status_code", 999) < 400
    out["separate_mobile_site"] = bool(d.get("final_url") and m.get("final_url")
                                       and urlparse(d["final_url"]).netloc != urlparse(m["final_url"]).netloc)
    out["mobile_optimized"] = m.get("has_viewport_meta", False)
    return out


def dns_lookup(url: str) -> dict:
    """Resolve the host to IP addresses (basic hosting footprint)."""
    url = _base(url)
    host = urlparse(url).hostname
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        return {"host": host, "resolved": False, "error": str(e)}
    ipv4 = sorted({i[4][0] for i in infos if i[0] == socket.AF_INET})
    ipv6 = sorted({i[4][0] for i in infos if i[0] == socket.AF_INET6})
    rdns = None
    if ipv4:
        try:
            rdns = socket.gethostbyaddr(ipv4[0])[0]
        except OSError:
            pass
    return {"host": host, "resolved": True, "ipv4": ipv4, "ipv6": ipv6, "reverse_dns": rdns}


TOOLS = {
    "check_accessibility": check_accessibility,
    "check_tls_certificate": check_tls_certificate,
    "inspect_http_headers": inspect_http_headers,
    "discover_public_endpoints": discover_public_endpoints,
    "detect_chatbot": detect_chatbot,
    "check_mobile_access": check_mobile_access,
    "dns_lookup": dns_lookup,
}

TOOL_LABELS = {
    "check_accessibility": "Website accessibility",
    "check_tls_certificate": "HTTPS / TLS certificate",
    "inspect_http_headers": "HTTP response & security headers",
    "discover_public_endpoints": "Public pages & endpoints",
    "detect_chatbot": "Chatbot / AI assistant presence",
    "check_mobile_access": "Mobile access",
    "dns_lookup": "DNS / hosting footprint",
}
