"""
page_modules/monitoring.py
---------------------------
Monitoring page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, small_spacer, large_spacer, render_node_selector, get_selected_node, alert_card, credentials_card
from utils.api_client import deploy_component, get_component, get_job_logs, assign_deployment_node, get_gate_status, verify_health, get_tool_insights, get_tool_credentials


def _status_banner(comp):
    status = comp["status"]
    job_id = comp.get("last_job_id") or "—"
    if status == "deployed":
        st.markdown(
            "<div style='background:#E7F9F0;border:1px solid #12B76A;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#0D9456;'>Monitoring stack is deployed</b>"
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


def render_monitoring():
    page_header("Monitoring", "Prometheus + Grafana observability stack — monitor your cluster metrics and configure real-time alerts", icon="📈")

    try:
        comp = get_component("monitoring")
    except Exception:
        st.error("Cannot reach backend on port 8000.")
        return

    status = comp["status"]
    job_id = comp.get("last_job_id")

    # ── prerequisite notices & gating ─────────────────────────────────────────
    gates = get_gate_status()
    monitoring_gate = gates.get("monitoring", {})
    is_unlocked = monitoring_gate.get("unlocked", True)
    
    if not is_unlocked:
        reason = monitoring_gate.get("reason", "Prerequisites not met")
        st.warning(f"**Prerequisite Missing:** {reason}", icon="⚠️")
        
        target_page = "Longhorn" if "Longhorn" in reason else "Kubernetes" if "Kubernetes" in reason else None
        if target_page:
            if st.button(f"Go to {target_page}", type="primary"):
                st.session_state.nav = target_page
                st.rerun()
        small_spacer()

    # ── action bar ─────────────────────────────────────────────────────────────
    _, c2, c3, c4 = st.columns([2, 1, 1, 1])
    with c2:
        if status == "deployed":
            try:
                creds = get_tool_credentials("monitoring")
                grafana_url = creds.get("url", "")
                if grafana_url and "error" not in creds:
                    st.link_button("Grafana 🔗", grafana_url, use_container_width=True)
                else:
                    st.button("Grafana", use_container_width=True, disabled=True)
            except Exception:
                st.button("Grafana", use_container_width=True, disabled=True)
    with c3:
        if status == "deployed":
            try:
                creds = get_tool_credentials("monitoring")
                prom_url = creds.get("prometheus_url", "")
                if prom_url and "error" not in creds:
                    st.link_button("Prometheus 🔗", prom_url, use_container_width=True)
                else:
                    st.button("Prometheus", use_container_width=True, disabled=True)
            except Exception:
                st.button("Prometheus", use_container_width=True, disabled=True)
    with c4:
        if status not in ("deployed", "running"):
            if st.button("Deploy Stack", type="primary", use_container_width=True, disabled=not is_unlocked):
                try:
                    job = deploy_component("monitoring")
                    st.session_state["monitoring_job_id"] = job["id"]
                    st.rerun()
                except _requests.HTTPError as e:
                    st.error(str(e))
        else:
            st.markdown(status_badge(status.title()), unsafe_allow_html=True)

    _status_banner(comp)

    # ── Verify Button ─────────────────────────────────────────────────────────
    if status == "deployed":
        checking = st.session_state.get("monitoring_verify_checking", False)
        if st.button("Verify Monitoring Health", disabled=checking, type="secondary"):
            st.session_state.monitoring_verify_checking = True
            st.rerun()

        if checking:
            with st.spinner("Checking Prometheus and Grafana pods..."):
                try:
                    res = verify_health("monitoring")
                    st.session_state.monitoring_verify_result = res
                except Exception as exc:
                    st.session_state.monitoring_verify_result = {"verified": False, "error": str(exc)}
                st.session_state.monitoring_verify_checking = False
                st.rerun()

        verify_res = st.session_state.get("monitoring_verify_result")
        if verify_res:
            if verify_res.get("verified"):
                st.success("✅ Prometheus and Grafana are running.")
            else:
                st.error(f"❌ Health check failed: {verify_res.get('error', 'Unknown error')}")
    
    # ── Credentials Display ───────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 🔑 Access Credentials")
        try:
            creds = get_tool_credentials("monitoring")
            credentials_card(creds)
        except Exception as exc:
            st.error(f"Could not load credentials: {str(exc)}")
        small_spacer()
    
    # ── Node Selector (before deployment) ─────────────────────────────────────
    if status == "remaining" and is_unlocked:
        small_spacer()
        st.markdown("---")
        selected_node = render_node_selector("monitoring", "Select Deployment Target Node")
        if selected_node:
            st.session_state.monitoring_target_node = selected_node
        small_spacer()

    # ── Component Insights ─────────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 📊 Monitoring Insights (Prometheus Alerts)")
        if st.button("Refresh Insights 🔄", key="mon_refresh"):
            st.session_state["mon_insights"] = None
        
        if "mon_insights" not in st.session_state or st.session_state["mon_insights"] is None:
            with st.spinner("Fetching live alerts data..."):
                try:
                    st.session_state["mon_insights"] = get_tool_insights("monitoring")
                except Exception as exc:
                    st.session_state["mon_insights"] = {"error": str(exc)}
                    
        insights = st.session_state.get("mon_insights", {})
        if "error" in insights:
            st.error(f"Could not load insights: {insights['error']}")
        elif "firing_alerts" in insights and insights["firing_alerts"]:
            alerts = insights["firing_alerts"]
            total = insights.get("total_firing", len(alerts))
            
            st.metric("🚨 Firing Alerts", total)
            
            # Convert to clean pandas DataFrame
            import pandas as pd
            
            clean_data = []
            for alert in alerts:
                alert_name = alert.get("name", "Unknown")
                severity = alert.get("severity", "warning")
                summary = alert.get("summary", "")
                active_at = alert.get("activeAt", "")
                
                # Format timestamp
                if active_at and "T" in str(active_at):
                    try:
                        active_at = str(active_at).replace("T", " ").split(".")[0]
                    except:
                        pass
                
                clean_data.append({
                    "Alert": alert_name,
                    "Severity": severity.upper(),
                    "Summary": summary,
                    "Active Since": active_at
                })
            
            df = pd.DataFrame(clean_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.markdown(
                """
                <div style="background:linear-gradient(135deg,#E7F9F0 0%,#D1FAE5 100%);
                            border:1px solid #12B76A;border-radius:14px;
                            padding:1.8rem 2rem;text-align:center;margin:1rem 0;">
                    <div style="font-size:2.5rem;margin-bottom:0.6rem;">✅</div>
                    <div style="font-weight:700;color:#0D9456;font-size:1.1rem;margin-bottom:0.4rem;">
                        All Clear!</div>
                    <div style="font-size:0.88rem;color:#047857;font-weight:500;">
                        No firing alerts. Monitoring API accessible and system is healthy.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    large_spacer()

    # ── live logs ──────────────────────────────────────────────────────────────
    active_job = st.session_state.get("monitoring_job_id") or job_id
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
        st.info("Deploy the monitoring stack to see live logs here.")
