"""
page_modules/gitlab.py
-----------------------
GitLab page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, small_spacer, large_spacer, render_node_selector, get_selected_node, metric_card, credentials_card
from utils.api_client import deploy_component, get_component, get_job_logs, assign_deployment_node, get_tool_insights, get_tool_credentials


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
    _, c3 = st.columns([4, 1])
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
    
    # ── Credentials Display ───────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 🔑 Access Credentials")
        try:
            creds = get_tool_credentials("gitlab")
            # Hide pipeline token / PAT from the UI
            creds = {k: v for k, v in creds.items() if "pat" not in str(k).lower() and "pipeline" not in str(k).lower()}
            credentials_card(creds)
        except Exception as exc:
            st.error(f"Could not load credentials: {str(exc)}")
        small_spacer()
    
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
            with st.spinner("Fetching live GitLab data..."):
                try:
                    st.session_state["gl_insights"] = get_tool_insights("gitlab")
                except Exception as exc:
                    st.session_state["gl_insights"] = {"error": str(exc)}
                    
        insights = st.session_state.get("gl_insights", {})
        if "error" in insights:
            err_msg = insights['error']
            if "starting up" in err_msg.lower():
                st.warning("⏳ GitLab is still starting up. Please wait and click **Refresh Insights**.", icon="⏳")
            else:
                st.error(f"Could not load insights: {err_msg}")
        elif "repos" in insights:
            repos = insights["repos"]
            total = insights.get("total", len(repos))

            if total == 0:
                st.markdown(
                    """
                    <div style="background:#F0EBFF;border:1px solid #D4C5F5;border-radius:14px;
                                padding:1.5rem 2rem;text-align:center;margin:1rem 0;">
                        <div style="font-size:2rem;margin-bottom:0.5rem;">🦊</div>
                        <div style="font-weight:700;color:#3D3560;font-size:1rem;margin-bottom:0.3rem;">
                            No Repositories Yet</div>
                        <div style="font-size:0.85rem;color:#8B85A0;">
                            GitLab is ready! Create your first project to see repositories here.</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                # Summary metrics
                public = sum(1 for r in repos if r.get("visibility", "").lower() == "public")
                private = sum(1 for r in repos if r.get("visibility", "").lower() == "private")
                internal = total - public - private

                m1, m2, m3 = st.columns(3)
                with m1:
                    metric_card("Total Repos", str(total), subtitle="GitLab projects")
                with m2:
                    metric_card("Public", str(public), subtitle="Visible to everyone")
                with m3:
                    metric_card("Private / Internal", f"{private} / {internal}", subtitle="Restricted access")

                small_spacer()

                # Individual repo cards
                for repo in repos:
                    vis = repo.get("visibility", "unknown")
                    if vis.lower() == "public":
                        vis_color, vis_bg, vis_icon = "#0D9456", "#E7F9F0", "🌐"
                    elif vis.lower() == "private":
                        vis_color, vis_bg, vis_icon = "#7C3AED", "#F0EBFF", "🔒"
                    else:
                        vis_color, vis_bg, vis_icon = "#1D4ED8", "#EFF6FF", "🏢"

                    web_url = repo.get("web_url", "")
                    url_html = ""
                    if web_url:
                        url_html = (
                            f'<a href="{web_url}" target="_blank" style="font-size:0.78rem;'
                            f'color:#7C3AED;text-decoration:none;font-weight:600;">Open in GitLab ↗</a>'
                        )

                    owner = repo.get("owner", "") or "—"
                    branch = repo.get("default_branch", "main")
                    last_activity = repo.get("last_activity", "Unknown")

                    st.markdown(
                        f"""
                        <div style="background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;
                                    padding:1rem 1.4rem;margin-bottom:0.8rem;
                                    box-shadow:0 2px 8px rgba(80,30,160,0.06);">
                            <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.8rem;">
                                <div style="display:flex;align-items:center;gap:0.8rem;">
                                    <div style="width:38px;height:38px;border-radius:10px;
                                                background:linear-gradient(135deg,#E24329,#FCA326);
                                                display:flex;align-items:center;justify-content:center;
                                                color:#FFF;font-size:1.1rem;flex-shrink:0;">🦊</div>
                                    <div>
                                        <div style="font-weight:700;color:#1A1433;font-size:0.95rem;
                                                    letter-spacing:-0.01em;">{repo.get('name', 'unknown')}</div>
                                        <div style="font-size:0.75rem;color:#8B85A0;margin-top:2px;
                                                    font-family:monospace;">{repo.get('path_with_namespace', '')}</div>
                                    </div>
                                </div>
                                <div style="display:flex;align-items:center;gap:8px;">
                                    <div style="display:inline-flex;align-items:center;gap:6px;
                                                background:{vis_bg};border:1px solid {vis_color}30;
                                                border-radius:20px;padding:4px 14px;">
                                        <span style="font-size:0.85rem;">{vis_icon}</span>
                                        <span style="font-size:0.78rem;font-weight:700;color:{vis_color};
                                                     text-transform:capitalize;">{vis}</span>
                                    </div>
                                </div>
                            </div>
                            <div style="display:flex;gap:2rem;margin-top:1rem;padding-top:0.8rem;
                                        border-top:1px solid #F0EBFF;flex-wrap:wrap;align-items:center;">
                                <div>
                                    <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                                text-transform:uppercase;letter-spacing:0.04em;">Owner</div>
                                    <div style="font-size:0.88rem;font-weight:600;color:#221C33;margin-top:2px;">
                                        {owner}</div>
                                </div>
                                <div>
                                    <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                                text-transform:uppercase;letter-spacing:0.04em;">Branch</div>
                                    <div style="font-size:0.88rem;font-weight:600;color:#221C33;margin-top:2px;">
                                        🌿 {branch}</div>
                                </div>
                                <div>
                                    <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                                text-transform:uppercase;letter-spacing:0.04em;">Last Activity</div>
                                    <div style="font-size:0.88rem;font-weight:600;color:#221C33;margin-top:2px;">
                                        {last_activity}</div>
                                </div>
                                <div style="margin-left:auto;">{url_html}</div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
        elif "runners" in insights and insights["runners"]:
            # Fallback: show runner pods
            runners = insights["runners"]
            
            st.markdown(
                """
                <div style="font-weight:700;font-size:1rem;color:#221C33;
                            margin-bottom:0.8rem;display:flex;align-items:center;gap:8px;">
                    <span>🏃</span> GitLab Runner Pods
                </div>
                """,
                unsafe_allow_html=True,
            )
            
            for r in runners:
                phase = r.get("phase", "Unknown")
                name = r.get("name", 'unknown-runner')
                
                # Color and icon based on phase
                if phase == "Running":
                    phase_color, phase_bg, phase_icon = "#0D9456", "#E7F9F0", "✅"
                elif phase == "Pending":
                    phase_color, phase_bg, phase_icon = "#F59E0B", "#FFF7ED", "⏳"
                elif phase == "Failed":
                    phase_color, phase_bg, phase_icon = "#DC2626", "#FEF2F2", "❌"
                else:
                    phase_color, phase_bg, phase_icon = "#6B7280", "#F3F4F6", "⚪"
                
                st.markdown(
                    f"""
                    <div style="background:#FFFFFF;border:1px solid #E0D8F5;border-left:4px solid {phase_color};
                                border-radius:12px;padding:1rem 1.3rem;margin-bottom:0.7rem;
                                box-shadow:0 2px 6px rgba(80,30,160,0.05);
                                transition:all 0.2s ease;">
                        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.8rem;">
                            <div style="display:flex;align-items:center;gap:0.9rem;">
                                <div style="width:36px;height:36px;border-radius:8px;
                                            background:linear-gradient(135deg,#E24329,#FCA326);
                                            display:flex;align-items:center;justify-content:center;
                                            color:#FFF;font-size:1rem;flex-shrink:0;font-weight:700;">R</div>
                                <div>
                                    <div style="font-weight:600;color:#1A1433;font-size:0.88rem;
                                                font-family:monospace;letter-spacing:-0.02em;">{name}</div>
                                    <div style="font-size:0.7rem;color:#8B85A0;margin-top:2px;font-weight:500;">
                                        GitLab Runner Pod</div>
                                </div>
                            </div>
                            <div style="display:inline-flex;align-items:center;gap:8px;
                                        background:{phase_bg};border:1px solid {phase_color}40;
                                        border-radius:20px;padding:6px 16px;">
                                <span style="font-size:0.9rem;">{phase_icon}</span>
                                <span style="font-size:0.8rem;font-weight:700;color:{phase_color};
                                             text-transform:capitalize;">{phase}</span>
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("No GitLab data found or API not accessible.")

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
