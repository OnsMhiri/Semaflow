"""
page_modules/longhorn.py
-------------------------
Longhorn page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, large_spacer, alert_card, small_spacer
from utils.api_client import deploy_component, get_component, get_job_logs, get_gate_status, verify_health


def _status_banner(comp):
    status = comp["status"]
    job_id = comp.get("last_job_id") or "—"
    if status == "deployed":
        st.markdown(
            "<div style='background:#E7F9F0;border:1px solid #12B76A;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#0D9456;'>Longhorn is deployed</b>"
            "</div>", unsafe_allow_html=True)
    elif status == "running":
        st.markdown(
            "<div style='background:#EFF6FF;border:1px solid #3B82F6;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#1D4ED8;'>Deployment in progress…</b>"
            "</div>", unsafe_allow_html=True)
    elif status == "failed":
        st.markdown(
            "<div style='background:#FEF2F2;border:1px solid #EF4444;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#DC2626;'>Last deployment failed</b>"
            "</div>", unsafe_allow_html=True)


def render_longhorn():
    page_header("Longhorn", "Deploy distributed block storage for persistent volumes", icon="💾")

    try:
        comp = get_component("longhorn")
    except Exception:
        st.error("Cannot reach backend on port 8000.")
        return

    status = comp["status"]
    job_id = comp.get("last_job_id")

    # ── prerequisite notices & gating ─────────────────────────────────────────
    gates = get_gate_status()
    longhorn_gate = gates.get("longhorn", {})
    is_unlocked = longhorn_gate.get("unlocked", True)
    
    if not is_unlocked:
        reason = longhorn_gate.get("reason", "Prerequisites not met")
        st.warning(f"**Prerequisite Missing:** {reason}", icon="⚠️")
        
        target_page = "Kubernetes" if "Kubernetes" in reason else None
        if target_page:
            if st.button(f"Go to {target_page}", type="primary"):
                st.session_state.nav = target_page
                st.rerun()
        small_spacer()

    # ── action bar ─────────────────────────────────────────────────────────────
    _, c3 = st.columns([3, 1])
    with c3:
        if status not in ("deployed", "running"):
            if st.button("Deploy Longhorn", type="primary", use_container_width=True, disabled=not is_unlocked):
                try:
                    job = deploy_component("longhorn")
                    st.session_state["longhorn_job_id"] = job["id"]
                    st.rerun()
                except _requests.HTTPError as e:
                    st.error(str(e))
        else:
            st.markdown(status_badge(status.title()), unsafe_allow_html=True)

    _status_banner(comp)

    # ── Verify Button ─────────────────────────────────────────────────────────
    if status == "deployed":
        checking = st.session_state.get("longhorn_verify_checking", False)
        if st.button("Verify Longhorn Health", disabled=checking, type="secondary"):
            st.session_state.longhorn_verify_checking = True
            st.rerun()

        if checking:
            with st.spinner("Checking Longhorn pods and storage classes..."):
                try:
                    res = verify_health("longhorn")
                    st.session_state.longhorn_verify_result = res
                except Exception as exc:
                    st.session_state.longhorn_verify_result = {"verified": False, "error": str(exc)}
                st.session_state.longhorn_verify_checking = False
                st.rerun()

        verify_res = st.session_state.get("longhorn_verify_result")
        if verify_res:
            if verify_res.get("verified"):
                st.success("✅ Longhorn is running and StorageClass is ready.")
            else:
                st.error(f"❌ Health check failed: {verify_res.get('error', 'Unknown error')}")

    # ── component access (if deployed) ────────────────────────────────────────
    if status == "deployed":
        st.markdown("### Access Longhorn")
        st.markdown(
            "<div style='background:#F8F9FA;padding:1rem;border-radius:8px;border:1px solid #E9ECEF;text-align:center;margin-bottom:2rem;'>"
            "<b>💾 Longhorn UI</b><br>"
            "<code>kubectl port-forward -n longhorn-system svc/longhorn-frontend 8080:80</code><br><br>"
            "Then open <code>http://localhost:8080</code>"
            "</div>", unsafe_allow_html=True
        )

    # ── live logs ──────────────────────────────────────────────────────────────
    active_job = st.session_state.get("longhorn_job_id") or job_id
    if active_job:
        st.markdown("**Deployment Logs**")
        try:
            data = get_job_logs(active_job, offset=0)
            lines = [(str(i), "INFO", l) for i, l in enumerate(data.get("lines", []))]
            console_logs(lines, max_height=380, title="")
            if data.get("status") == "running":
                time.sleep(3)
                st.rerun()
        except Exception:
            st.info("Logs not available yet.")
    else:
        st.info("Deploy Longhorn to see live logs here.")
