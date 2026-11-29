"""Offline test of the OpenAI-compatible agent loop (Groq / Gemini / xAI / Ollama path).

A fake Chat Completions server plays the model: turn 1 asks for two real tools, one off-list
target and one call with malformed arguments; turn 2 returns a report. The test checks that the
tools ran through the guardrail, errors went back to the model, and the run is labeled with the
provider and model. No API key or internet needed; nothing is saved to history.

Run:  .venv\\Scripts\\python.exe -m evaluation.test_openai_loop
"""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from recon import agent, providers, store

from .common import MOCK_URL, ensure_mock, mock_release

REQUESTS = []


def _call(cid, name, args):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": args}}


class FakeModel(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        REQUESTS.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if len(REQUESTS) == 1:
            msg = {"role": "assistant", "content": "Checking reachability and chatbot first.",
                   "tool_calls": [
                       _call("c1", "check_accessibility", json.dumps({"url": MOCK_URL})),
                       _call("c2", "detect_chatbot", json.dumps({"url": MOCK_URL})),
                       _call("c3", "detect_chatbot", json.dumps({"url": "https://google.com"})),
                       _call("c4", "dns_lookup", "{not json"),
                   ]}
        else:
            msg = {"role": "assistant", "content": "## Executive summary\n- Chatbot detected (Ada)."}
        out = json.dumps({"choices": [{"index": 0, "message": msg,
                                       "finish_reason": "tool_calls" if msg.get("tool_calls") else "stop"}]})
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out.encode())


def main():
    ensure_mock()
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/v1"

    with mock.patch.dict(providers.PROVIDERS["groq"], {"base_url": base}), \
            mock.patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}), \
            mock.patch.object(store, "save_scan", lambda *a, **k: 0), mock_release(2):
        result = agent.ReconRun(MOCK_URL, "Has the client added a chatbot?", use_ai=True,
                                provider="groq", model="fake-model").run()
    server.shutdown()

    trace = result["trace"]
    ran = [e["tool"] for e in trace if e["kind"] == "tool"]
    blocked = [e for e in trace if e["kind"] == "blocked"]
    tool_msgs = {m["tool_call_id"]: json.loads(m["content"])
                 for m in REQUESTS[1]["body"]["messages"] if m["role"] == "tool"}
    first = REQUESTS[0]

    checks = {
        "posted to /v1/chat/completions": first["path"] == "/v1/chat/completions",
        "sent bearer key": first["auth"] == "Bearer test-key",
        "sent model name": first["body"]["model"] == "fake-model",
        "sent 8 tools in function format": len(first["body"]["tools"]) == 8
                                           and first["body"]["tools"][0]["type"] == "function",
        "system prompt first": first["body"]["messages"][0]["role"] == "system",
        "ran the two in-scope tools": ran == ["check_accessibility", "detect_chatbot"],
        "chatbot found on release 2": result["findings"]["detect_chatbot"]["chatbot_detected"] is True,
        "off-list call blocked": len(blocked) == 1 and tool_msgs["c3"]["error"] == "OUT_OF_SCOPE",
        "malformed args returned as error": tool_msgs["c4"]["error"] == "BAD_ARGUMENTS",
        "all 4 results sent back": set(tool_msgs) == {"c1", "c2", "c3", "c4"},
        "model's report used": result["report"].startswith("## Executive summary"),
        "mode names provider and model": result["mode"] == "AI agent (Groq (free tier): fake-model)",
        "model's reasoning shown": any(e["kind"] == "thought" for e in trace),
    }
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    failed = [n for n, ok in checks.items() if not ok]
    print(f"\n{len(checks) - len(failed)}/{len(checks)} passed")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
