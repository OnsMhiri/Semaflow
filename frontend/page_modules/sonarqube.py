"""
page_modules/sonarqube.py
--------------------------
SonarQube page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, small_spacer, large_spacer, render_node_selector, get_selected_node, alert_card
from utils.api_client import deploy_component, get_component, get_job_logs, assign_deployment_node, get_gate_status, verify_health, get_tool_insights


def _status_banner(comp):
    status = comp["status"]
    job_id = comp.get("last_job_id") or "—"
    if status == "deployed":
        st.markdown(
            "<div style='background:#E7F9F0;border:1px solid #12B76A;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#0D9456;'>SonarQube is deployed</b>"
            f"<span style='color:#0D9456;font-size:0.82rem;margin-left:12px;'>last job: {job_id}</span>"
            "</div>", unsafe_allow_html=True)
    elif status == "running":
        st.markdown(
            "<div style='background:#EFF6FF;border:1px solid #3B82F6;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#1D4ED8;'>Deployment in progress…</b>"
            f"<span style='color:#1D4ED8;font-size:0.82rem;margin-left:12px;'>job: {job_id}</span>"
            "</div>", unsafe_allow_html=True)
    elif status == "failed":
        st.markdown(
            "<div style='background:#FEF2F2;border:1px solid #EF4444;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#DC2626;'>Last deployment failed</b>"
            f"<span style='color:#DC2626;font-size:0.82rem;margin-left:12px;'>job: {job_id}</span>"
            "</div>", unsafe_allow_html=True)


def render_sonarqube():
    page_header("SonarQube", "Code quality and security analysis — automatically detect bugs, vulnerabilities, and code smells", icon="🧪")

    try:
        comp = get_component("sonarqube")
    except Exception:
        st.error("Cannot reach backend on port 8000.")
        return

    status = comp["status"]
    job_id = comp.get("last_job_id")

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

    _, c2, c3 = st.columns([3, 1, 1])
    with c2:
        if status == "deployed" and st.button("Open Web UI", use_container_width=True):
            st.info("Access SonarQube via http://<sonarqube-worker-ip>:9000")
    with c3:
        if status not in ("deployed", "running"):
            if st.button("Deploy SonarQube", type="primary", use_container_width=True, disabled=not is_unlocked):
                try:
                    job = deploy_component("sonarqube")
                    st.session_state["sonarqube_job_id"] = job["id"]
                    st.rerun()
                except _requests.HTTPError as e:
                    st.error(str(e))
        else:
            st.markdown(status_badge(status.title()), unsafe_allow_html=True)

    _status_banner(comp)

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
    
    # ── Node Selector (before deployment) ─────────────────────────────────────
    if status == "remaining" and is_unlocked:
        small_spacer()
        st.markdown("---")
        selected_node = render_node_selector("sonarqube", "Select Deployment Target Node")
        if selected_node:
            st.session_state.sonarqube_target_node = selected_node
        small_spacer()

    # ── Component Insights ─────────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 📊 SonarQube Insights")
        if st.button("Refresh Insights 🔄", key="sonar_refresh"):
            st.session_state["sonar_insights"] = None
        
        if "sonar_insights" not in st.session_state or st.session_state["sonar_insights"] is None:
            with st.spinner("Fetching live SonarQube data..."):
                try:
                    st.session_state["sonar_insights"] = get_tool_insights("sonarqube")
                except Exception as exc:
                    st.session_state["sonar_insights"] = {"error": str(exc)}
                    
        insights = st.session_state.get("sonar_insights", {})
        if "error" in insights:
            st.error(f"Could not load insights: {insights['error']}")
        elif "projects" in insights and insights["projects"]:
            st.metric("Total Projects", insights.get("total", len(insights["projects"])))
            st.dataframe(insights["projects"], use_container_width=True)
        else:
            st.info("No SonarQube projects found or SonarQube API not accessible.")

    large_spacer()

    active_job = st.session_state.get("sonarqube_job_id") or job_id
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
