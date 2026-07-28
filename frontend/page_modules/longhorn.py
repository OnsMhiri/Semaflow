"""
page_modules/longhorn.py
-------------------------
Longhorn page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, large_spacer, alert_card, small_spacer, metric_card
from utils.api_client import deploy_component, get_component, get_job_logs, get_gate_status, verify_health, get_tool_insights


def _status_banner(comp):
    status = comp["status"]
    job_id = comp.get("last_job_id") or "—"
    if status == "deployed":
        st.markdown(
            "<div style='background:#E7F9F0;border:1px solid #12B76A;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            f"<b style='color:#0D9456;'>Longhorn is deployed</b>"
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


def render_longhorn():
    page_header("Longhorn", "Distributed block storage — provision highly available persistent volumes for your Kubernetes applications", icon="💾")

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
    _, c2, c3 = st.columns([3, 1, 1])
    with c2:
        if status == "deployed":
            try:
                from utils.api_client import get_tool_credentials
                creds = get_tool_credentials("longhorn")
                url = creds.get("url", "")
                if url and "error" not in creds:
                    st.link_button("Open Web UI 🔗", url, use_container_width=True)
                else:
                    st.button("Open Web UI", use_container_width=True, disabled=True, help="URL not available yet")
            except Exception:
                st.button("Open Web UI", use_container_width=True, disabled=True)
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

    # ── Component Insights ─────────────────────────────────────────────────────
    if status == "deployed":
        st.markdown("### 📊 Longhorn Volumes (PVCs)")
        if st.button("Refresh Insights 🔄", key="lh_refresh"):
            st.session_state["lh_insights"] = None
        
        if "lh_insights" not in st.session_state or st.session_state["lh_insights"] is None:
            with st.spinner("Fetching live volume data..."):
                try:
                    st.session_state["lh_insights"] = get_tool_insights("longhorn")
                except Exception as exc:
                    st.session_state["lh_insights"] = {"error": str(exc)}
                    
        insights = st.session_state.get("lh_insights", {})
        if "error" in insights:
            st.error(f"Could not load insights: {insights['error']}")
        elif "volumes" in insights and insights["volumes"]:
            vols = insights["volumes"]

            # ── Summary metrics row ───────────────────────────────────
            total_capacity = sum(v.get("size_gb", 0) for v in vols)
            total_used = sum(v.get("actual_size_gb", 0) for v in vols)
            healthy = sum(1 for v in vols if v.get("state", "").lower() in ("attached", "detached", "healthy"))

            m1, m2, m3, m4 = st.columns(4)
            with m1:
                metric_card("Total Volumes", str(len(vols)), subtitle="Provisioned PVCs")
            with m2:
                metric_card("Total Capacity", f"{total_capacity:.1f} Gi", subtitle="Provisioned storage")
            with m3:
                metric_card("Actual Usage", f"{total_used:.2f} Gi", subtitle="Consumed on disk")
            with m4:
                badge_kind = "green" if healthy == len(vols) else "orange"
                metric_card("Healthy", f"{healthy}/{len(vols)}", badge_text="All OK" if healthy == len(vols) else "Degraded", badge_kind=badge_kind)

            small_spacer()

            # ── Individual volume cards ───────────────────────────────
            for vol in vols:
                state = vol.get("state", "Unknown")
                state_lower = state.lower()
                if state_lower in ("attached", "healthy", "active"):
                    state_color, state_bg = "#0D9456", "#E7F9F0"
                elif state_lower in ("detached",):
                    state_color, state_bg = "#1D4ED8", "#EFF6FF"
                elif state_lower in ("fault", "error", "degraded"):
                    state_color, state_bg = "#DC2626", "#FEF2F2"
                else:
                    state_color, state_bg = "#7C3AED", "#F0EBFF"

                created = vol.get("created_at", "Unknown")
                if "T" in str(created):
                    created = str(created).replace("T", " ").split(".")[0]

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
                                            color:#FFF;font-size:1.1rem;flex-shrink:0;">💾</div>
                                <div>
                                    <div style="font-weight:700;color:#1A1433;font-size:0.95rem;
                                                letter-spacing:-0.01em;word-break:break-all;">{vol.get('name', 'unknown')}</div>
                                    <div style="font-size:0.75rem;color:#8B85A0;margin-top:2px;">Created {created}</div>
                                </div>
                            </div>
                            <div style="display:inline-flex;align-items:center;gap:6px;
                                        background:{state_bg};border:1px solid {state_color}30;
                                        border-radius:20px;padding:4px 14px;">
                                <span style="width:8px;height:8px;border-radius:50%;background:{state_color};"></span>
                                <span style="font-size:0.78rem;font-weight:700;color:{state_color};
                                             text-transform:capitalize;">{state}</span>
                            </div>
                        </div>
                        <div style="display:flex;gap:2rem;margin-top:1rem;padding-top:0.8rem;
                                    border-top:1px solid #F0EBFF;flex-wrap:wrap;">
                            <div>
                                <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                            text-transform:uppercase;letter-spacing:0.04em;">Provisioned</div>
                                <div style="font-size:1.05rem;font-weight:700;color:#221C33;margin-top:2px;">
                                    {vol.get('size_gb', 0):.1f} <span style="font-size:0.8rem;color:#8B85A0;">Gi</span></div>
                            </div>
                            <div>
                                <div style="font-size:0.7rem;font-weight:600;color:#8B85A0;
                                            text-transform:uppercase;letter-spacing:0.04em;">Actual Usage</div>
                                <div style="font-size:1.05rem;font-weight:700;color:#221C33;margin-top:2px;">
                                    {vol.get('actual_size_gb', 0):.2f} <span style="font-size:0.8rem;color:#8B85A0;">Gi</span></div>
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("No Longhorn volumes found or Longhorn API not accessible.")

    large_spacer()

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
