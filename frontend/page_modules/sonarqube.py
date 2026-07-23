"""
page_modules/sonarqube.py
--------------------------
SonarQube page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, small_spacer, large_spacer, render_node_selector, get_selected_node, alert_card
from utils.api_client import deploy_component, get_component, get_job_logs, assign_deployment_node, get_gate_status, verify_health, get_component_ip


def _status_banner(status):
    if status == "deployed":
        st.markdown(
            "<div style='background:#E7F9F0;border:1px solid #12B76A;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#0D9456;'>SonarQube is deployed</b>"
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


def render_sonarqube():
    page_header("SonarQube", "Deploy and access your code quality and security scanner", icon="🧪")

    try:
        comp = get_component("sonarqube")
    except Exception:
        st.error("Cannot reach backend on port 8000.")
        return

    status = comp["status"]
    job_id = comp.get("last_job_id")
    session_job_id = st.session_state.get("sonarqube_job_id")
    deploy_attempted = st.session_state.get("sonarqube_deploy_attempted", False)

    # Hide stale failed state unless this session triggered deployment.
    if status == "failed" and not (session_job_id or deploy_attempted):
        status = "remaining"

    # ── prerequisite notices & gating ─────────────────────────────────────────
    gates = get_gate_status()
    sonarqube_gate = gates.get("sonarqube", {})
    is_unlocked = sonarqube_gate.get("unlocked", True)
    
    if not is_unlocked:
        reason = sonarqube_gate.get("reason", "Prerequisites not met")
        st.warning(f"**Prerequisite Missing:** {reason}", icon="⚠️")
        
        target_page = "Longhorn" if "Longhorn" in reason else "Kubernetes" if "Kubernetes" in reason else None
        if target_page:
            if st.button(f"Go to {target_page}", type="primary"):
                st.session_state.nav = target_page
                st.rerun()
        small_spacer()

    is_deploying = st.session_state.get("deploying_sonarqube", False)
    
    _, c3 = st.columns([3, 1])
    with c3:
        if status not in ("deployed", "running") and not is_deploying:
            if st.button("Deploy SonarQube", type="primary", use_container_width=True, disabled=not is_unlocked):
                st.session_state.deploying_sonarqube = True
                st.rerun()
        elif status in ("deployed", "running"):
            st.markdown(status_badge(status.title()), unsafe_allow_html=True)

    _status_banner(status)

    # ── Verify Button ─────────────────────────────────────────────────────────
    if status == "deployed":
        checking = st.session_state.get("sonarqube_verify_checking", False)
        if st.button("Verify SonarQube Health", disabled=checking, type="secondary"):
            st.session_state.sonarqube_verify_checking = True
            st.rerun()

        if checking:
            with st.spinner("Checking SonarQube pods and services..."):
                try:
                    res = verify_health("sonarqube")
                    st.session_state.sonarqube_verify_result = res
                except Exception as exc:
                    st.session_state.sonarqube_verify_result = {"verified": False, "error": str(exc)}
                st.session_state.sonarqube_verify_checking = False
                st.rerun()

        verify_res = st.session_state.get("sonarqube_verify_result")
        if verify_res:
            if verify_res.get("verified"):
                st.success("✅ SonarQube is running and accessible.")
            else:
                st.error(f"❌ Health check failed: {verify_res.get('error', 'Unknown error')}")
    
    # ── Node Selector (after clicking deploy) ─────────────────────────────────
    if is_deploying:
        st.markdown("### Deploy SonarQube")
        if not is_unlocked:
            st.warning("Cannot deploy SonarQube. Prerequisites not met.", icon="⚠️")
            if st.button("Cancel", key="cancel_sonar"):
                st.session_state.deploying_sonarqube = False
                st.rerun()
        else:
            selected_node = render_node_selector("sonarqube_deploy", "Select Target Node")
            
            c1, c2 = st.columns([1, 1])
            with c1:
                if st.button("Cancel", use_container_width=True):
                    st.session_state.deploying_sonarqube = False
                    st.rerun()
            with c2:
                if st.button("Confirm Deployment", type="primary", use_container_width=True, disabled=not selected_node):
                    try:
                        assign_deployment_node("sonarqube", selected_node)
                        job = deploy_component("sonarqube")
                        st.session_state["sonarqube_job_id"] = job["id"]
                        st.session_state["sonarqube_deploy_attempted"] = True
                        st.session_state["deploying_sonarqube"] = False
                        st.rerun()
                    except _requests.HTTPError as e:
                        st.error(str(e))
        small_spacer()

    # ── component access (if deployed) ────────────────────────────────────────
    if status == "deployed":
        st.markdown("### Access SonarQube")
        ip = get_component_ip("sonarqube")
        st.link_button("🚀 Open SonarQube UI", f"http://{ip}:30090", type="primary", use_container_width=True)
        
        st.markdown(
            f"""
            <div style='background:#F8F9FA;padding:1.5rem;border-radius:12px;
                        border:1px solid #E9ECEF;margin-top:1rem;margin-bottom:2rem;
                        box-shadow: 0 4px 12px rgba(0,0,0,0.03);'>
                <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;'>
                    <span style='color:#495057; font-size:0.95rem; font-weight:600;'>Username</span>
                    <code style='font-size:1.1rem; padding:4px 8px; background:#fff; border:1px solid #dee2e6; border-radius:6px; color:#212529;'>admin</code>
                </div>
                <div style='display:flex; justify-content:space-between; align-items:center;'>
                    <span style='color:#495057; font-size:0.95rem; font-weight:600;'>Initial Password</span>
                    <code style='font-size:1.1rem; padding:4px 8px; background:#fff; border:1px solid #dee2e6; border-radius:6px; color:#E02424;'>admin</code>
                </div>
                <div style='margin-top:12px; font-size:0.85em; color:#6C757D; text-align:center;'>
                    <i>You will be required to change this password on your first login.</i>
                </div>
            </div>
            """, unsafe_allow_html=True
        )

    active_job = st.session_state.get("sonarqube_job_id")
    if not active_job and (status == "running" or deploy_attempted):
        active_job = job_id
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
        st.info("Deploy SonarQube to see live logs here.")
