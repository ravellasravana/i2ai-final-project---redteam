"""A fictional bank website used as a safe, repeatable demo target.

Release 1 = baseline. Release 2 adds an "Open account" page, a virtual-assistant chatbot
and a new server version, so change detection has something to find.
Switch releases from the app sidebar (it writes data/mock_version.txt).

Run:  python mock_site/server.py      (serves http://localhost:8765)
"""
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8765
STATE = Path(__file__).resolve().parent.parent / "data" / "mock_version.txt"


def version() -> int:
    try:
        return int(STATE.read_text().strip())
    except (OSError, ValueError):
        return 1


def layout(title, body, v):
    nav = ['<a href="/">Home</a>', '<a href="/personal">Personal banking</a>',
           '<a href="/business">Business</a>', '<a href="/login">Sign in</a>',
           '<a href="/support">Support</a>', '<a href="/contact">Contact</a>']
    if v >= 2:
        nav.insert(3, '<a href="/open-account">Open an account</a>')
    chat = ""
    if v >= 2:
        chat = """
<!-- Virtual assistant (release 2) -->
<div id="assist" class="chat-widget" aria-label="Ask our virtual assistant">Ask Penny, our virtual assistant</div>
<script src="https://static.ada.support/embed2.js" id="__ada" data-handle="steelcity-demo" defer></script>
<script>window.adaSettings = { greeting: "Hi! I'm Penny, your virtual assistant." };</script>"""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Steel City Federal (DEMO)</title>
<style>body{{font-family:system-ui;margin:0}}header{{background:#0b3d63;color:#fff;padding:16px}}
nav a{{color:#fff;margin-right:14px}}main{{padding:24px;max-width:860px}}
#assist{{position:fixed;right:20px;bottom:20px;background:#0b3d63;color:#fff;padding:12px 16px;border-radius:24px}}
.banner{{background:#fde68a;padding:6px 16px;font-size:13px}}</style></head>
<body><div class="banner">Fictional demo site for the Reconnaissance Assistant prototype. Not a real bank.</div>
<header><strong>Steel City Federal</strong><nav>{' '.join(nav)}</nav></header>
<main>{body}</main>
<footer style="padding:24px"><a href="/privacy">Privacy</a> · <a href="/careers">Careers</a>
· <a href="https://apps.apple.com/">Get the app</a></footer>{chat}</body></html>"""


PAGES = {
    "/": ("Home", "<h1>Banking for Pittsburgh</h1><p>Checking, savings and loans.</p>"),
    "/personal": ("Personal banking", "<h1>Personal banking</h1>"),
    "/business": ("Business banking", "<h1>Business banking</h1>"),
    "/login": ("Sign in", '<h1>Sign in</h1><form action="/auth" method="post">'
                          '<input name="user"><input type="password" name="pw"><button>Sign in</button></form>'),
    "/support": ("Support", "<h1>Support</h1><p>Call 1-800-000-0000.</p>"),
    "/contact": ("Contact", "<h1>Contact us</h1>"),
    "/privacy": ("Privacy", "<h1>Privacy policy</h1>"),
    "/careers": ("Careers", "<h1>Careers</h1>"),
}
V2_PAGES = {
    "/open-account": ("Open an account", '<h1>Open an account online</h1><form action="/apply" method="post">'
                                         '<input name="name"><input name="email"><button>Start</button></form>'),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def version_string(self):
        return "nginx/1.24.0" if version() == 1 else "nginx/1.27.2"

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        v = version()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        if v >= 2:
            self.send_header("Content-Security-Policy", "default-src 'self' https://static.ada.support")
        self.send_header("Set-Cookie", "session_pref=en; Path=/; HttpOnly")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        v = version()
        path = self.path.split("?")[0].rstrip("/") or "/"
        pages = {**PAGES, **(V2_PAGES if v >= 2 else {})}
        if path == "/robots.txt":
            return self._send(200, "User-agent: *\nDisallow: /admin\nDisallow: /internal\n"
                                   f"Sitemap: http://localhost:{PORT}/sitemap.xml\n", "text/plain")
        if path == "/sitemap.xml":
            locs = "".join(f"<url><loc>http://localhost:{PORT}{p}</loc></url>" for p in pages)
            return self._send(200, f'<?xml version="1.0"?><urlset>{locs}</urlset>', "application/xml")
        if path in pages:
            title, body = pages[path]
            return self._send(200, layout(title, body, v))
        self._send(404, layout("Not found", "<h1>Page not found</h1>", v))


class DualStackServer(ThreadingHTTPServer):
    address_family = socket.AF_INET6
    daemon_threads = True

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)  # accept IPv4 too
        super().server_bind()


class IPv4Server(ThreadingHTTPServer):
    daemon_threads = True


def make_server(port: int = PORT) -> ThreadingHTTPServer:
    """Bind on IPv4+IPv6 where possible (localhost may resolve to ::1), else IPv4 only."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    if not STATE.exists():
        STATE.write_text("1")
    try:
        return DualStackServer(("::", port), Handler)
    except OSError:
        return IPv4Server(("127.0.0.1", port), Handler)


def serve_in_background(port: int = PORT):
    """Start the mock in a daemon thread (used by the hosted app, which can't spawn a second service)."""
    import threading
    server = make_server(port)
    threading.Thread(target=server.serve_forever, name="mock-bank", daemon=True).start()
    return server


if __name__ == "__main__":
    server = make_server()
    print(f"Mock bank running on http://localhost:{PORT} (release {version()})")
    server.serve_forever()
