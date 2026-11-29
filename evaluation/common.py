"""Shared helpers for the evaluation scripts: start the mock bank and switch its release."""
import json
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "evaluation" / "results"
MOCK_URL = "http://localhost:8765"
VERSION_FILE = ROOT / "data" / "mock_version.txt"


def mock_running() -> bool:
    try:
        return requests.get(MOCK_URL, timeout=2).status_code == 200
    except requests.RequestException:
        return False


def ensure_mock() -> None:
    """Start mock_site/server.py in the background if it is not already serving."""
    if mock_running():
        return
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    subprocess.Popen([sys.executable, str(ROOT / "mock_site" / "server.py")], creationflags=flags)
    for _ in range(40):
        time.sleep(0.25)
        if mock_running():
            return
    raise RuntimeError(f"Mock bank did not start on {MOCK_URL}")


@contextmanager
def mock_release(n: int):
    """Serve release n for the duration of the block, then restore the previous release.

    The server re-reads data/mock_version.txt on every request, so no restart is needed."""
    old = VERSION_FILE.read_text().strip() if VERSION_FILE.exists() else "1"
    VERSION_FILE.write_text(str(n))
    try:
        yield
    finally:
        VERSION_FILE.write_text(old)


def save_json(name: str, data) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / name
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    return path


def save_text(name: str, text: str) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / name
    path.write_text(text, encoding="utf-8")
    return path
