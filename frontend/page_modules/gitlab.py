"""
page_modules/gitlab.py
-----------------------
GitLab page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, small_spacer, large_spacer, render_node_selector, get_selected_node
from utils.api_client import deploy_component, get_component, get_job_logs, assign_deployment_node, get_tool_insights


def _status_banner(comp):
    status = comp["status"]
    job_id = comp.get("last_job_id") or "—"
    updated = comp.get("last_updated") or "—"

    if status == "deployed":
        st.markdown(
            "<div style='background:#E7F9F0;border:1px solid #12B76A;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            "<b style='color:#0D9456;'>GitLab is deployed</b>"
            f"<span style='color:#0D9456;font-size:0.82rem;margin-left:12px;'>last job: {job_id}</span>"
            "</div>", unsafe_allow_html=True)
    elif status == "running":
        st.markdown(
            "<div style='background:#EFF6FF;border:1px solid #3B82F6;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            "<b style='color:#1D4ED8;'>Deployment in progress…</b>"
            f"<span style='color:#1D4ED8;font-size:0.82rem;margin-left:12px;'>job: {job_id}</span>"
            "</div>", unsafe_allow_html=True)
    elif status == "failed":
        st.markdown(
            "<div style='background:#FEF2F2;border:1px solid #EF4444;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            "<b style='color:#DC2626;'>Last deployment failed</b>"
            f"<span style='color:#DC2626;font-size:0.82rem;margin-left:12px;'>job: {job_id}</span>"
            "</div>", unsafe_allow_html=True)


def render_gitlab():
    page_header("GitLab", "Source control and CI/CD pipelines — host your repositories and run automated workflows securely", icon="🦊")

    try:
        comp = get_component("gitlab")
    except Exception:
        st.error("Cannot reach backend on port 8000.")
        return

    status = comp["status"]
    job_id = comp.get("last_job_id")

    # ── prerequisite notice ───────────────────────────────────────────────────
    k8s_deployed = False
    try:
        from utils.api_client import get_component as _gc
        k8s = _gc("kubernetes_cluster")
        k8s_deployed = (k8s["status"] == "deployed")
        
        if not k8s_deployed:
            st.warning("**Kubernetes cluster** is not deployed yet. Deploy it first from the **Kubernetes** page.", icon="ℹ️")
    except Exception:
        pass

    # ── action bar ────────────────────────────────────────────────────────────
    _, c2, c3 = st.columns([3, 1, 1])
    with c2:
        if status == "deployed" and st.button("Open Web UI", use_container_width=True):
            st.info("Navigate to http://<gitlab-worker-ip> in your browser.")
    with c3:
        if status not in ("deployed", "running"):
            if st.button("Deploy GitLab", type="primary", use_container_width=True):
                try:
                    job = deploy_component("gitlab")
                    st.session_state["gitlab_job_id"] = job["id"]
                    st.rerun()
                except _requests.HTTPError as e:
                    st.error(str(e))
        else:
            st.markdown(status_badge(status.title()), unsafe_allow_html=True)

    _status_banner(comp)
    
    # ── Node Selector (before deployment) ─────────────────────────────────────
    if status == "remaining" and k8s_deployed:
        small_spacer()
        st.markdown("---")
        selected_node = render_node_selector("gitlab", "Select Deployment Target Node")
        if selected_node:
            st.session_state.gitlab_target_node = selected_node
            
            # Update inventory with node assignment
            try:
                assign_deployment_node("gitlab", selected_node)
                st.success(f"Deployment target set to: **{selected_node}**")
            except Exception as e:
                st.error(f"Failed to assign node: {str(e)}")
        small_spacer()

    # ── Component Insights ─────────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 📊 GitLab Insights")
        if st.button("Refresh Insights 🔄", key="gl_refresh"):
            st.session_state["gl_insights"] = None
        
        if "gl_insights" not in st.session_state or st.session_state["gl_insights"] is None:
            with st.spinner("Fetching live GitLab runners data..."):
                try:
                    st.session_state["gl_insights"] = get_tool_insights("gitlab")
                except Exception as exc:
                    st.session_state["gl_insights"] = {"error": str(exc)}
                    
        insights = st.session_state.get("gl_insights", {})
        if "error" in insights:
            st.error(f"Could not load insights: {insights['error']}")
        elif "runners" in insights and insights["runners"]:
            st.dataframe(insights["runners"], use_container_width=True)
        else:
            st.info("No GitLab runners found or API not accessible.")

    large_spacer()

    # ── live logs ─────────────────────────────────────────────────────────────
    active_job = st.session_state.get("gitlab_job_id") or job_id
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
        st.info("Deploy GitLab to see live logs here.")
