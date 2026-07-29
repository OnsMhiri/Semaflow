"""
page_modules/sonarqube.py
--------------------------
SonarQube page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, small_spacer, large_spacer, render_node_selector, get_selected_node, alert_card, metric_card, credentials_card
from utils.api_client import deploy_component, get_component, get_job_logs, assign_deployment_node, get_gate_status, verify_health, get_tool_insights, get_tool_credentials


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
        if status == "deployed":
            try:
                from utils.api_client import get_tool_credentials
                creds = get_tool_credentials("sonarqube")
                url = creds.get("url", "")
                if url and "error" not in creds:
                    st.link_button("Open Web UI 🔗", url, use_container_width=True)
                else:
                    st.button("Open Web UI", use_container_width=True, disabled=True, help="URL not available yet")
            except Exception:
                st.button("Open Web UI", use_container_width=True, disabled=True)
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
    
    # ── Credentials Display ───────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 🔑 Access Credentials")
        try:
            creds = get_tool_credentials("sonarqube")
            credentials_card(creds)
        except Exception as exc:
            st.error(f"Could not load credentials: {str(exc)}")
        small_spacer()
    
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
            err_msg = insights['error']
            # Detect startup / connectivity issues and show a friendlier message
            if "starting up" in err_msg.lower() or "initializing" in err_msg.lower():
                st.warning("⏳ SonarQube is still starting up. Please wait a minute and click **Refresh Insights**.", icon="⏳")
            elif "connect" in err_msg.lower() or "timeout" in err_msg.lower():
                st.warning("🔌 Cannot reach SonarQube API. The service may still be initializing after deployment. Try again in a moment.", icon="🔌")
            else:
                st.error(f"Could not load insights: {err_msg}")
        elif "projects" in insights:
            projects = insights["projects"]
            total = insights.get("total", len(projects))

            if total == 0:
                # Freshly deployed — no projects yet
                st.markdown(
                    """
                    <div style="background:#F0EBFF;border:1px solid #D4C5F5;border-radius:14px;
                                padding:1.5rem 2rem;text-align:center;margin:1rem 0;">
                        <div style="font-size:2rem;margin-bottom:0.5rem;">🧪</div>
                        <div style="font-weight:700;color:#3D3560;font-size:1rem;margin-bottom:0.3rem;">
                            No Projects Yet</div>
                        <div style="font-size:0.85rem;color:#8B85A0;">
                            SonarQube is ready! Create a project and run your first analysis to see results here.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                # ── Summary metrics ───────────────────────────────────
                public = sum(1 for p in projects if p.get("visibility", "").lower() == "public")
                private = total - public
                analyzed = sum(1 for p in projects if p.get("lastAnalysisDate", "Never") != "Never")

                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    metric_card("Total Projects", str(total), subtitle="Registered in SonarQube")
                with m2:
                    metric_card("Analyzed", str(analyzed), subtitle="With at least 1 scan", badge_text="Active" if analyzed > 0 else "None", badge_kind="green" if analyzed > 0 else "muted")
                with m3:
                    metric_card("Public", str(public), subtitle="Visible to everyone")
                with m4:
                    metric_card("Private", str(private), subtitle="Restricted access")

                small_spacer()

                # ── Individual project cards ──────────────────────────
                for proj in projects:
                    vis = proj.get("visibility", "unknown")
                    if vis.lower() == "public":
                        vis_color, vis_bg, vis_icon = "#0D9456", "#E7F9F0", "🌐"
                    else:
                        vis_color, vis_bg, vis_icon = "#7C3AED", "#F0EBFF", "🔒"

                    last_analysis = proj.get("lastAnalysisDate", "Never")
                    if last_analysis != "Never" and "T" in str(last_analysis):
                        last_analysis = str(last_analysis).replace("T", " ").split("+")[0]

                    st.markdown(
                        f"""
                        <div style="background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;
                                    padding:1rem 1.4rem;margin-bottom:0.8rem;
                                    box-shadow:0 2px 8px rgba(80,30,160,0.06);">
                            <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.8rem;">
                                <div style="display:flex;align-items:center;gap:0.8rem;">
                                    <div style="width:38px;height:38px;border-radius:10px;
                                                background:linear-gradient(135deg,#7C3AED,#5B21B6);
                                                display:flex;align-items:center;justify-content:center;
                                                color:#FFF;font-size:1.1rem;flex-shrink:0;">🧪</div>
                                    <div>
                                        <div style="font-weight:700;color:#1A1433;font-size:0.95rem;
                                                    letter-spacing:-0.01em;">{proj.get('name', 'unknown')}</div>
                                        <div style="font-size:0.75rem;color:#8B85A0;margin-top:2px;
                                                    font-family:monospace;">{proj.get('key', '')}</div>
                                    </div>
                                </div>
                                <div style="display:inline-flex;align-items:center;gap:6px;
                                            background:{vis_bg};border:1px solid {vis_color}30;
                                            border-radius:20px;padding:4px 14px;">
                                    <span style="font-size:0.85rem;">{vis_icon}</span>
                                    <span style="font-size:0.78rem;font-weight:700;color:{vis_color};
                                                 text-transform:capitalize;">{vis}</span>
                                </div>
                            </div>
                            <div style="display:flex;gap:2rem;margin-top:1rem;padding-top:0.8rem;
                                        border-top:1px solid #F0EBFF;flex-wrap:wrap;">
                                <div>
                                    <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                                text-transform:uppercase;letter-spacing:0.04em;">Last Analysis</div>
                                    <div style="font-size:0.9rem;font-weight:600;color:#221C33;margin-top:2px;">
                                        {"✅ " + last_analysis if last_analysis != "Never" else "⏳ No analysis yet"}</div>
                                </div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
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
