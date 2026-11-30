"""Authorization guardrail: every tool call is checked against the approved-target list."""
import json
import os
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

SCOPE_FILE = Path(__file__).resolve().parent.parent / "data" / "approved_targets.json"

DEFAULT_TARGETS = [
    {"host": "localhost", "client": "Demo Bank (local mock target)",
     "authorization": "Internal test fixture", "approved_on": "2026-11-01"},
    {"host": "example.com", "client": "IANA example domain (public demo)",
     "authorization": "Reserved documentation domain", "approved_on": "2026-11-01"},
]


class OutOfScopeError(Exception):
    pass


def hosted() -> bool:
    """Public demo deployment (RECON_HOSTED=1): scope is locked to the demo targets."""
    return os.environ.get("RECON_HOSTED", "").strip().lower() in ("1", "true", "yes")


def load_targets() -> list[dict]:
    if hosted():
        # Anyone can open the public demo, so it never uses the client list and can't be widened.
        return [dict(t) for t in DEFAULT_TARGETS]
    if not SCOPE_FILE.exists():
        save_targets(DEFAULT_TARGETS)
    return json.loads(SCOPE_FILE.read_text(encoding="utf-8"))


def save_targets(targets: list[dict]) -> None:
    if hosted():
        raise OutOfScopeError("The approved-target list can't be changed on the public demo.")
    SCOPE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCOPE_FILE.write_text(json.dumps(targets, indent=2), encoding="utf-8")


def add_target(host: str, client: str, authorization: str) -> None:
    host = normalize_host(host)
    targets = [t for t in load_targets() if t["host"] != host]
    targets.append({"host": host, "client": client, "authorization": authorization,
                    "approved_on": date.today().isoformat()})
    save_targets(targets)


def remove_target(host: str) -> None:
    save_targets([t for t in load_targets() if t["host"] != host])


def normalize_host(value: str) -> str:
    value = value.strip()
    if "://" not in value:
        value = "http://" + value
    return (urlparse(value).hostname or "").lower()


def normalize_url(value: str) -> str:
    value = value.strip()
    if "://" not in value:
        value = "https://" + value
    return value.rstrip("/")


def assert_in_scope(url_or_host: str) -> str:
    """Raise OutOfScopeError unless the host (or a parent domain) is approved."""
    host = normalize_host(url_or_host)
    if host in ("127.0.0.1", "::1"):
        host = "localhost"
    for t in load_targets():
        approved = t["host"]
        if host == approved or host.endswith("." + approved):
            return host
    raise OutOfScopeError(
        f"'{host}' is not on the approved-target list. Add it (with written client "
        f"authorization) before running any checks."
    )
