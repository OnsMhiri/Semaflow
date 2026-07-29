"""
page_modules/argocd.py
-----------------------
ArgoCD page — real component status + deploy button + live logs.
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
            f"<b style='color:#0D9456;'>ArgoCD is deployed</b>"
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


def render_argocd():
    page_header("ArgoCD", "GitOps continuous delivery — automate application deployments directly from your Git repositories", icon="🐙")

    try:
        comp = get_component("argocd")
    except Exception:
        st.error("Cannot reach backend on port 8000.")
        return

    status = comp["status"]
    job_id = comp.get("last_job_id")

    # ── prerequisite notices & gating ─────────────────────────────────────────
    gates = get_gate_status()
    argocd_gate = gates.get("argocd", {})
    is_unlocked = argocd_gate.get("unlocked", True)
    
    if not is_unlocked:
        reason = argocd_gate.get("reason", "Prerequisites not met")
        st.warning(f"**Prerequisite Missing:** {reason}", icon="⚠️")
        
        target_page = "Kubernetes" if "Kubernetes" in reason else "Longhorn" if "Longhorn" in reason else None
        if target_page:
            if st.button(f"Go to {target_page}", type="primary"):
                st.session_state.nav = target_page
                st.rerun()
        small_spacer()

    # ── action bar ─────────────────────────────────────────────────────────────
    _, c2, c3 = st.columns([3, 1, 1])
    with c2:
        if status == "deployed":
            try:
                from utils.api_client import get_tool_credentials
                creds = get_tool_credentials("argocd")
                url = creds.get("url", "")
                if url and "error" not in creds:
                    st.link_button("Open Web UI 🔗", url, use_container_width=True)
                else:
                    st.button("Open Web UI", use_container_width=True, disabled=True, help="URL not available yet")
            except Exception:
                st.button("Open Web UI", use_container_width=True, disabled=True)
    with c3:
        if status not in ("deployed", "running"):
            if st.button("Deploy ArgoCD", type="primary", use_container_width=True, disabled=not is_unlocked):
                try:
                    job = deploy_component("argocd")
                    st.session_state["argocd_job_id"] = job["id"]
                    st.rerun()
                except _requests.HTTPError as e:
                    st.error(str(e))
        else:
            st.markdown(status_badge(status.title()), unsafe_allow_html=True)

    _status_banner(comp)

    # ── Verify Button ─────────────────────────────────────────────────────────
    if status == "deployed":
        checking = st.session_state.get("argocd_verify_checking", False)
        if st.button("Verify ArgoCD Health", disabled=checking, type="secondary"):
            st.session_state.argocd_verify_checking = True
            st.rerun()

        if checking:
            with st.spinner("Checking ArgoCD pods and services..."):
                try:
                    res = verify_health("argocd")
                    st.session_state.argocd_verify_result = res
                except Exception as exc:
                    st.session_state.argocd_verify_result = {"verified": False, "error": str(exc)}
                st.session_state.argocd_verify_checking = False
                st.rerun()

        verify_res = st.session_state.get("argocd_verify_result")
        if verify_res:
            if verify_res.get("verified"):
                st.success("✅ ArgoCD is running and accessible.")
            else:
                st.error(f"❌ Health check failed: {verify_res.get('error', 'Unknown error')}")
    
    # ── Credentials Display ───────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 🔑 Access Credentials")
        try:
            creds = get_tool_credentials("argocd")
            credentials_card(creds)
        except Exception as exc:
            st.error(f"Could not load credentials: {str(exc)}")
        small_spacer()
    
    # ── Node Selector (before deployment) ─────────────────────────────────────
    if status == "remaining" and is_unlocked:
        small_spacer()
        st.markdown("---")
        selected_node = render_node_selector("argocd", "Select Deployment Target Node")
        if selected_node:
            st.session_state.argocd_target_node = selected_node
        small_spacer()

    # ── Component Insights ─────────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 📊 ArgoCD Applications")
        if st.button("Refresh Insights 🔄", key="argo_refresh"):
            st.session_state["argo_insights"] = None
        
        if "argo_insights" not in st.session_state or st.session_state["argo_insights"] is None:
            with st.spinner("Fetching live application data..."):
                try:
                    st.session_state["argo_insights"] = get_tool_insights("argocd")
                except Exception as exc:
                    st.session_state["argo_insights"] = {"error": str(exc)}
                    
        insights = st.session_state.get("argo_insights", {})
        if "error" in insights:
            st.error(f"Could not load insights: {insights['error']}")
        elif "applications" in insights and insights["applications"]:
            apps = insights["applications"]

            # Summary metrics
            synced = sum(1 for a in apps if a.get("sync_status", "").lower() == "synced")
            outofsync = sum(1 for a in apps if a.get("sync_status", "").lower() == "outofsync")
            healthy = sum(1 for a in apps if a.get("health_status", "").lower() == "healthy")

            m1, m2, m3, m4 = st.columns(4)
            with m1:
                metric_card("Total Apps", str(len(apps)), subtitle="ArgoCD applications")
            with m2:
                metric_card("Synced", str(synced), subtitle="In sync with Git")
            with m3:
                metric_card("Out of Sync", str(outofsync), subtitle="Need attention")
            with m4:
                metric_card("Healthy", str(healthy), subtitle="Running fine")

            small_spacer()

            # Individual application cards
            for app in apps:
                sync_st = app.get("sync_status", "Unknown")
                health_st = app.get("health_status", "Unknown")
                synced_at = app.get("synced_at", "")
                dest_server = app.get("dest_server", "")
                dest_ns = app.get("dest_namespace", "")

                # Sync status styling
                if sync_st.lower() == "synced":
                    sync_color, sync_bg, sync_icon = "#0D9456", "#E7F9F0", "✅"
                elif sync_st.lower() == "outofsync":
                    sync_color, sync_bg, sync_icon = "#F79009", "#FEF3E4", "🔄"
                else:
                    sync_color, sync_bg, sync_icon = "#8B85A0", "#F5F3FA", "❓"

                # Health status styling
                if health_st.lower() == "healthy":
                    h_color, h_icon = "#0D9456", "💚"
                elif health_st.lower() == "degraded":
                    h_color, h_icon = "#F79009", "💛"
                elif health_st.lower() in ("progressing", "suspended"):
                    h_color, h_icon = "#1D4ED8", "🔵"
                else:
                    h_color, h_icon = "#EF4444", "❤️‍🩹"

                # Format sync time
                if synced_at and "T" in str(synced_at):
                    synced_at_fmt = str(synced_at).replace("T", " ").split(".")[0].replace("Z", "")
                else:
                    synced_at_fmt = synced_at or "Never"

                # Destination URL link (opens in new tab)
                dest_html = ""
                if dest_server:
                    dest_html = (
                        f'<a href="{dest_server}" target="_blank" '
                        f'style="font-size:0.78rem;color:#7C3AED;text-decoration:none;'
                        f'font-weight:600;">🌐 {dest_server} ↗</a>'
                    )

                st.markdown(
                    f"""
                    <div style="background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;
                                padding:1rem 1.4rem;margin-bottom:0.8rem;
                                box-shadow:0 2px 8px rgba(80,30,160,0.06);">
                        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:0.8rem;">
                            <div style="display:flex;align-items:center;gap:0.8rem;">
                                <div style="width:38px;height:38px;border-radius:10px;
                                            background:linear-gradient(135deg,#EF7B2C,#E04E2C);
                                            display:flex;align-items:center;justify-content:center;
                                            color:#FFF;font-size:1.1rem;flex-shrink:0;">🐙</div>
                                <div>
                                    <div style="font-weight:700;color:#1A1433;font-size:0.95rem;
                                                letter-spacing:-0.01em;">{app.get('name', 'unknown')}</div>
                                    <div style="font-size:0.75rem;color:#8B85A0;margin-top:2px;
                                                font-family:monospace;">{app.get('path', '')}</div>
                                </div>
                            </div>
                            <div style="display:flex;align-items:center;gap:8px;">
                                <div style="display:inline-flex;align-items:center;gap:6px;
                                            background:{sync_bg};border:1px solid {sync_color}30;
                                            border-radius:20px;padding:4px 14px;">
                                    <span style="font-size:0.85rem;">{sync_icon}</span>
                                    <span style="font-size:0.78rem;font-weight:700;color:{sync_color};">
                                        {sync_st}</span>
                                </div>
                                <div style="display:inline-flex;align-items:center;gap:4px;
                                            padding:4px 10px;">
                                    <span style="font-size:0.8rem;">{h_icon}</span>
                                    <span style="font-size:0.75rem;font-weight:600;color:{h_color};">
                                        {health_st}</span>
                                </div>
                            </div>
                        </div>
                        <div style="display:flex;gap:2rem;margin-top:1rem;padding-top:0.8rem;
                                    border-top:1px solid #F0EBFF;flex-wrap:wrap;align-items:center;">
                            <div>
                                <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                            text-transform:uppercase;letter-spacing:0.04em;">Repo</div>
                                <div style="font-size:0.82rem;font-weight:600;color:#221C33;margin-top:2px;
                                            max-width:260px;overflow:hidden;text-overflow:ellipsis;
                                            white-space:nowrap;">{app.get('repo', '—')}</div>
                            </div>
                            <div>
                                <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                            text-transform:uppercase;letter-spacing:0.04em;">Namespace</div>
                                <div style="font-size:0.82rem;font-weight:600;color:#221C33;margin-top:2px;">
                                    📦 {dest_ns or '—'}</div>
                            </div>
                            <div>
                                <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                            text-transform:uppercase;letter-spacing:0.04em;">Last Synced</div>
                                <div style="font-size:0.82rem;font-weight:600;color:#221C33;margin-top:2px;">
                                    🕐 {synced_at_fmt}</div>
                            </div>
                            <div style="margin-left:auto;">{dest_html}</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                """
                <div style="background:#F0EBFF;border:1px solid #D4C5F5;border-radius:14px;
                            padding:1.5rem 2rem;text-align:center;margin:1rem 0;">
                    <div style="font-size:2rem;margin-bottom:0.5rem;">🐙</div>
                    <div style="font-weight:700;color:#3D3560;font-size:1rem;margin-bottom:0.3rem;">
                        No Applications Yet</div>
                    <div style="font-size:0.85rem;color:#8B85A0;">
                        ArgoCD is ready! Create your first application to see deployments here.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    large_spacer()

    # ── live logs ──────────────────────────────────────────────────────────────
    active_job = st.session_state.get("argocd_job_id") or job_id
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
        st.info("Deploy ArgoCD to see live logs here.")
