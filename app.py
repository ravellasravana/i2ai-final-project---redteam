"""Streamlit UI for the AI Reconnaissance Assistant.   Run:  streamlit run app.py"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

ROOT = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

st.set_page_config(page_title="Recon Assistant", page_icon="🛰️", layout="wide")

# Hosted (Streamlit Community Cloud): keys and RECON_HOSTED come from the app's Secrets.
try:
    for _k, _v in st.secrets.items():
        if isinstance(_v, (str, int, bool)) and not os.environ.get(_k):
            os.environ[_k] = str(_v)
except Exception:  # no secrets file locally
    pass

from recon import providers, scope, store  # noqa: E402
from recon.agent import ReconRun  # noqa: E402
from recon.tools import TOOL_LABELS  # noqa: E402

MOCK_URL = "http://localhost:8765"
MOCK_STATE = ROOT / "data" / "mock_version.txt"
HOSTED = scope.hosted()


# ---------------------------------------------------------------- mock target helpers
def mock_running():
    try:
        return requests.get(MOCK_URL, timeout=1).status_code == 200
    except requests.RequestException:
        return False


def start_mock():
    MOCK_STATE.parent.mkdir(exist_ok=True)
    if not MOCK_STATE.exists():
        MOCK_STATE.write_text("1")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    subprocess.Popen([sys.executable, str(ROOT / "mock_site" / "server.py")], creationflags=flags)


def mock_version():
    try:
        return int(MOCK_STATE.read_text().strip())
    except (OSError, ValueError):
        return 1


@st.cache_resource
def hosted_mock():
    """On the hosted app the mock bank runs in a background thread of this same server."""
    if not mock_running():
        from mock_site import server
        server.serve_in_background()
    return True


if HOSTED:
    hosted_mock()


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("🛰️ Recon Assistant")
    names = list(providers.PROVIDERS)
    provider = st.selectbox(
        "Model provider", names, index=names.index(providers.default_provider()),
        format_func=lambda p: providers.PROVIDERS[p]["label"]
        + ("" if providers.is_configured(p) else " (no key)"))
    model = st.text_input("Model", value=providers.default_model(provider), key=f"model_{provider}")
    ready = providers.is_configured(provider)
    use_ai = st.toggle("AI agent mode", value=ready, disabled=not ready,
                       help="The selected model decides which checks to run and writes the report. "
                            "Off = fixed rule-based checklist.")
    if not ready:
        keys = " or ".join(f"`{k}`" for k in providers.PROVIDERS[provider]["key_env"])
        st.caption(f"No {keys} in `.env`, so rule-based mode is used. Add the key and restart the app.")
    elif provider == "ollama":
        st.caption("Needs Ollama running with this model pulled (`ollama pull "
                   f"{model}`). On a laptop CPU expect 1–3 minutes per assessment.")
    if use_ai:
        st.caption(f"Running on **{providers.label(provider, model)}**")

    st.divider()
    st.subheader("Demo target")
    if mock_running():
        v = mock_version()
        st.success(f"Steel City Federal (mock) running, release {v}")
        new_v = st.radio("Website release", [1, 2], index=v - 1, horizontal=True,
                         help="Release 2 adds an Open-account page, a chatbot and a server upgrade.")
        if new_v != v:
            MOCK_STATE.write_text(str(new_v))
            st.rerun()
    elif HOSTED:
        st.warning("Mock bank site is starting. Refresh the page in a few seconds.")
    else:
        st.warning("Mock bank site is not running.")
        if st.button("Start mock bank site"):
            start_mock()
            st.rerun()

    st.divider()
    st.subheader("Approved targets")
    targets = scope.load_targets()
    st.dataframe(pd.DataFrame(targets)[["host", "client"]], hide_index=True, use_container_width=True)
    if HOSTED:
        st.caption("Public demo: targets are locked to the fictional mock bank and example.com. "
                   "Client sites can only be assessed in a local install with written authorization.")
    else:
        with st.expander("Add approved target"):
            h = st.text_input("Host (e.g. bank.example.com)")
            c = st.text_input("Client name")
            a = st.text_input("Authorization reference (SOW / letter #)")
            ok = st.checkbox("I confirm written client authorization for passive recon of this host")
            if st.button("Add", disabled=not (h and c and a and ok)):
                scope.add_target(h, c, a)
                st.rerun()
        with st.expander("Remove target"):
            rm = st.selectbox("Host", [t["host"] for t in targets], key="rm")
            if st.button("Remove"):
                scope.remove_target(rm)
                st.rerun()

# ---------------------------------------------------------------- main
st.title("AI Reconnaissance Assistant")
st.caption("Automates the repeatable, passive information-gathering phase of a red-team engagement, "
           "for approved targets only. No exploitation, no credential testing.")
if HOSTED:
    st.info("**Public demo.** The target is *Steel City Federal*, a fictional bank site running inside this app "
            "(it shows as `localhost:8765` because it runs on the same server). Switch its release in the sidebar, "
            "then run again to see change detection. History is shared by all visitors and resets when the app restarts.")

tab_run, tab_history = st.tabs(["Run assessment", "History & changes"])

with tab_run:
    col1, col2 = st.columns([2, 3])
    with col1:
        presets = [MOCK_URL] + [f"https://{t['host']}" for t in targets if t["host"] != "localhost"]
        choice = st.selectbox("Target", presets + ["Other..."])
        target = st.text_input("URL", value="" if choice == "Other..." else choice)
    with col2:
        instruction = st.text_area(
            "Analyst request (optional)", height=96,
            placeholder="e.g. Standard baseline. Or: 'Has the client added a chatbot or new account-opening pages?'")
    run = st.button("Run reconnaissance", type="primary", disabled=not target)

    if run:
        try:
            ReconRun(target, instruction, use_ai=use_ai, provider=provider, model=model)  # scope check first
        except scope.OutOfScopeError as e:
            st.error(f"🚫 Blocked by scope guardrail: {e}")
            st.stop()

        log = st.status("Running reconnaissance...", expanded=True)

        def on_event(e):
            k = e["kind"]
            if k == "start":
                log.write(f"**Mode:** {e['mode']} · **Target:** {e['url']} · "
                          f"**Previous scan:** {e['previous'] or 'none'}")
            elif k == "thought":
                log.markdown(f"> 🧠 _{e['text']}_")
            elif k == "tool":
                icon = "✅" if e.get("ok") else "⚠️"
                extra = f" ({e['ms']} ms)" if e.get("ms") is not None else ""
                log.write(f"{icon} `{e['tool']}` — {e['label']}{extra}  \n<small>{e.get('reason', '')}</small>",
                          unsafe_allow_html=True)
            elif k == "skip":
                log.write(f"⏭️ Skipped {e['label']}: {e['reason']}")
            elif k == "blocked":
                log.write(f"🚫 {e['reason']}")
            elif k == "note":
                log.info(e["text"])
            elif k == "done":
                log.write(f"Finished in **{e['duration_s']} s**")

        result = ReconRun(target, instruction, on_event=on_event, use_ai=use_ai,
                          provider=provider, model=model).run()
        log.update(label=f"Done: {len(result['findings'])} checks in {result['duration_s']} s",
                   state="complete", expanded=False)
        st.session_state["last_result"] = result

    result = st.session_state.get("last_result")
    if result:
        f = result["findings"]
        acc, bot = f.get("check_accessibility", {}), f.get("detect_chatbot", {})
        ep, tls = f.get("discover_public_endpoints", {}), f.get("check_tls_certificate", {})
        m = st.columns(5)
        m[0].metric("Reachable", "Yes" if acc.get("reachable") else ("No" if acc else "-"))
        m[1].metric("HTTPS", "Valid" if tls.get("certificate_valid") else ("No" if tls else "-"))
        m[2].metric("Public paths", ep.get("total_public_paths", "-"))
        m[3].metric("Chatbot", "Yes" if bot.get("chatbot_detected") else ("No" if bot else "-"))
        m[4].metric("Changes vs last", len(result["changes"]) if result["previous"] else "first scan")

        if result["changes"]:
            st.subheader("🔔 Changes since last assessment")
            st.dataframe(pd.DataFrame(result["changes"])[["severity", "area", "summary"]],
                         hide_index=True, use_container_width=True)

        left, right = st.columns([3, 2])
        with left:
            st.subheader("Report")
            st.markdown(result["report"])
            st.download_button("Download report (.md)", result["report"],
                               file_name=f"recon_{result['host']}_{result['id']}.md")
        with right:
            st.subheader("Raw findings")
            for name, data in f.items():
                with st.expander(TOOL_LABELS.get(name, name)):
                    st.json(data)
            st.download_button("Download findings (.json)", json.dumps(f, indent=2, default=str),
                               file_name=f"recon_{result['host']}_{result['id']}.json")

with tab_history:
    scans = store.list_scans()
    if not scans:
        st.info("No assessments yet.")
    else:
        df = pd.DataFrame(scans)
        st.dataframe(df, hide_index=True, use_container_width=True)
        hosts = sorted(df["host"].unique())
        host = st.selectbox("Compare two assessments for", hosts)
        host_scans = [s for s in scans if s["host"] == host]
        labels = {s["id"]: f"#{s['id']} · {s['started_at']} · {s['mode']}" for s in host_scans}
        if len(host_scans) >= 2:
            c1, c2 = st.columns(2)
            old_id = c1.selectbox("Older", list(labels), index=1, format_func=labels.get)
            new_id = c2.selectbox("Newer", list(labels), index=0, format_func=labels.get)
            changes = store.diff_findings(store.get_scan(old_id)["findings"], store.get_scan(new_id)["findings"])
            if changes:
                st.dataframe(pd.DataFrame(changes)[["severity", "area", "summary"]],
                             hide_index=True, use_container_width=True)
            else:
                st.success("No differences between these assessments.")
        else:
            st.caption("Run at least two assessments of this host to compare them.")
        with st.expander("View a past report"):
            sid = st.selectbox("Assessment", list(labels), format_func=labels.get, key="view")
            st.markdown(store.get_scan(sid)["report"])
        if st.button(f"Clear history for {host}"):
            store.delete_history(host)
            st.rerun()
