"""
page_modules/settings.py
-------------------------
Per-user settings page.
All values come from session state or the live backend — zero mock data.
"""

import streamlit as st
import requests as _req

from components import page_header, small_spacer, large_spacer
from utils.api_client import BASE_URL
from utils.session import get_session_info


def _fetch_backend_health() -> dict:
    try:
        r = _req.get(f"{BASE_URL}/health", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception:
        return {}


def _fetch_user_projects(username: str) -> list:
    try:
        r = _req.get(f"{BASE_URL}/projects", params={"owner": username}, timeout=6)
        r.raise_for_status()
        return r.json()
    except Exception:
        return []


def _fetch_component_summary(username: str) -> tuple[int, int, list]:
    """Returns (deployed_count, total_count, component_list)."""
    try:
        r = _req.get(f"{BASE_URL}/components", params={"owner": username}, timeout=6)
        r.raise_for_status()
        comps = r.json()
        deployed = sum(1 for c in comps if c.get("status") == "deployed")
        return deployed, len(comps), comps
    except Exception:
        return 0, 0, []


def render_settings():
    username  = st.session_state.get("username", "")
    full_name = st.session_state.get("full_name", "") or username

    page_header("Settings", "Your profile and platform information", icon="⚙️")

    # ── User Profile ──────────────────────────────────────────────────────────
    st.markdown(
        "<div style='font-size:0.95rem;font-weight:700;color:#221C33;"
        "margin-bottom:0.6rem;'>👤 User Profile</div>",
        unsafe_allow_html=True,
    )

    p1, p2, p3 = st.columns(3)
    with p1:
        st.text_input("Username",  value=username,  disabled=True)
    with p2:
        st.text_input("Full Name", value=full_name, disabled=True)
    with p3:
        st.text_input("Role",      value="Platform Engineer", disabled=True)

    small_spacer()
    
    # ── Session Information ───────────────────────────────────────────────────
    st.markdown(
        "<div style='font-size:0.95rem;font-weight:700;color:#221C33;"
        "margin-bottom:0.6rem;'>🔒 Session Security</div>",
        unsafe_allow_html=True,
    )
    
    session_info = get_session_info()
    
    if session_info["active"]:
        elapsed_min = session_info["elapsed_minutes"]
        remaining_min = session_info["remaining_minutes"]
        timeout_hours = session_info["timeout_hours"]
        
        # Color code remaining time
        if remaining_min > 60:
            time_color = "#12B76A"  # Green - plenty of time
        elif remaining_min > 30:
            time_color = "#F79009"  # Orange - getting low
        else:
            time_color = "#EF4444"  # Red - expiring soon
        
        st.markdown(
            f"""
            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;
                        margin-bottom:1rem;">
              <div style="background:#fff;border:1px solid #E0D8F5;border-radius:12px;
                          padding:1rem 1.2rem;">
                <div style="font-size:0.75rem;color:#8B85A0;font-weight:600;
                            text-transform:uppercase;letter-spacing:0.05em;">Session Active</div>
                <div style="font-size:1.4rem;font-weight:800;color:#12B76A;
                            margin-top:4px;">{elapsed_min} min</div>
                <div style="font-size:0.72rem;color:#B8B2CE;margin-top:2px;">
                  logged in</div>
              </div>
              <div style="background:#fff;border:1px solid #E0D8F5;border-radius:12px;
                          padding:1rem 1.2rem;">
                <div style="font-size:0.75rem;color:#8B85A0;font-weight:600;
                            text-transform:uppercase;letter-spacing:0.05em;">Time Remaining</div>
                <div style="font-size:1.4rem;font-weight:800;color:{time_color};
                            margin-top:4px;">{remaining_min} min</div>
                <div style="font-size:0.72rem;color:#B8B2CE;margin-top:2px;">
                  until timeout</div>
              </div>
              <div style="background:#fff;border:1px solid #E0D8F5;border-radius:12px;
                          padding:1rem 1.2rem;">
                <div style="font-size:0.75rem;color:#8B85A0;font-weight:600;
                            text-transform:uppercase;letter-spacing:0.05em;">Session Timeout</div>
                <div style="font-size:1.4rem;font-weight:800;color:#221C33;
                            margin-top:4px;">{timeout_hours:.0f}h</div>
                <div style="font-size:0.72rem;color:#B8B2CE;margin-top:2px;">
                  inactivity limit</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
        st.markdown(
            """
            <div style="background:#F0EBFF;border:1px solid #D4C5F5;border-radius:10px;
                        padding:10px 14px;margin-bottom:16px;">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:1.1rem;">🔐</span>
                <div style="color:#5A5278;font-size:0.83rem;">
                  Your session is secured with encrypted tokens. User data is not exposed in URLs.
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    small_spacer()

    # ── Platform Status (live) ────────────────────────────────────────────────
    st.markdown(
        "<div style='font-size:0.95rem;font-weight:700;color:#221C33;"
        "margin-bottom:0.6rem;'>📊 Platform Status</div>",
        unsafe_allow_html=True,
    )

    health          = _fetch_backend_health()
    deployed, total, comp_list = _fetch_component_summary(username)
    user_projects   = _fetch_user_projects(username)

    backend_ok = bool(health)
    b_color    = "#12B76A" if backend_ok else "#EF4444"
    b_label    = "Online" if backend_ok else "Offline"

    # Progress percentage for components
    progress_pct = int((deployed / total * 100) if total > 0 else 0)
    if progress_pct == 100:
        prog_color = "#12B76A"
    elif progress_pct >= 50:
        prog_color = "#F79009"
    else:
        prog_color = "#7C3AED"

    st.markdown(
        f"""
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;
                    margin-bottom:1rem;">
          <div style="background:#fff;border:1px solid #E0D8F5;border-radius:12px;
                      padding:1rem 1.2rem;">
            <div style="font-size:0.75rem;color:#8B85A0;font-weight:600;
                        text-transform:uppercase;letter-spacing:0.05em;">Backend</div>
            <div style="font-size:1.4rem;font-weight:800;color:{b_color};
                        margin-top:4px;">{b_label}</div>
            <div style="font-size:0.72rem;color:#B8B2CE;margin-top:2px;">
              port 8000</div>
          </div>
          <div style="background:#fff;border:1px solid #E0D8F5;border-radius:12px;
                      padding:1rem 1.2rem;">
            <div style="font-size:0.75rem;color:#8B85A0;font-weight:600;
                        text-transform:uppercase;letter-spacing:0.05em;">Components</div>
            <div style="font-size:1.4rem;font-weight:800;color:{prog_color};
                        margin-top:4px;">{deployed} / {total}</div>
            <div style="font-size:0.72rem;color:#B8B2CE;margin-top:2px;">deployed</div>
            <div style="margin-top:6px;background:#F0EBFF;border-radius:6px;height:6px;overflow:hidden;">
              <div style="width:{progress_pct}%;height:100%;background:{prog_color};
                          border-radius:6px;transition:width 0.5s;"></div>
            </div>
          </div>
          <div style="background:#fff;border:1px solid #E0D8F5;border-radius:12px;
                      padding:1rem 1.2rem;">
            <div style="font-size:0.75rem;color:#8B85A0;font-weight:600;
                        text-transform:uppercase;letter-spacing:0.05em;">My Projects</div>
            <div style="font-size:1.4rem;font-weight:800;color:#221C33;
                        margin-top:4px;">{len(user_projects)}</div>
            <div style="font-size:0.72rem;color:#B8B2CE;margin-top:2px;">
              owned by {username}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Component Breakdown ────────────────────────────────────────────────────
    if comp_list:
        _COMP_ICONS = {
            "k8s": "☸️", "kubernetes": "☸️", "longhorn": "💾", "gitlab": "🦊",
            "argocd": "🐙", "sonarqube": "🧪", "monitoring": "📈",
            "bootstrap": "🚀", "preflight": "✅",
        }
        _STATUS_STYLES = {
            "deployed":  ("#0D9456", "#E7F9F0"),
            "running":   ("#1D4ED8", "#EFF6FF"),
            "failed":    ("#DC2626", "#FEF2F2"),
            "remaining": ("#8B85A0", "#F5F3FA"),
        }

        comp_cards_html = ""
        for c in comp_list:
            cname  = c.get("name", "unknown")
            status = c.get("status", "remaining")
            icon   = _COMP_ICONS.get(cname, "📦")
            s_color, s_bg = _STATUS_STYLES.get(status, ("#8B85A0", "#F5F3FA"))

            comp_cards_html += (
                f'<div style="display:inline-flex;align-items:center;gap:8px;'
                f'background:{s_bg};border:1px solid {s_color}25;'
                f'border-radius:10px;padding:6px 14px;margin:4px;">'
                f'<span style="font-size:1rem;">{icon}</span>'
                f'<span style="font-weight:700;font-size:0.82rem;color:#221C33;">{cname.title()}</span>'
                f'<span style="width:8px;height:8px;border-radius:50%;background:{s_color};"></span>'
                f'<span style="font-size:0.72rem;font-weight:600;color:{s_color};'
                f'text-transform:capitalize;">{status}</span>'
                f'</div>'
            )

        st.markdown(
            f'<div style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:1rem;">'
            f'{comp_cards_html}</div>',
            unsafe_allow_html=True,
        )

    # ── My Projects quick list ─────────────────────────────────────────────────
    if user_projects:
        st.markdown(
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;"
            "margin-bottom:0.5rem;'>📁 My Projects</div>",
            unsafe_allow_html=True,
        )
        for proj in sorted(user_projects,
                           key=lambda p: p.get("created_at", ""), reverse=True):
            protected  = proj.get("branch_protected", False)
            lock       = "🔒" if protected else "🔓"
            lock_color = "#12B76A" if protected else "#9CA3AF"
            pipeline   = proj.get("pipeline", [])
            stage_summary = " → ".join(
                f"<span style='color:{_stage_color(s['status'])};'>{s['name']}</span>"
                for s in pipeline
            )
            st.markdown(
                f"<div style='padding:7px 10px;border-bottom:1px solid #F0EBFF;"
                f"display:flex;justify-content:space-between;align-items:center;'>"
                f"<div>"
                f"<b style='font-size:0.85rem;color:#221C33;'>{proj['name']}</b> "
                f"<span style='font-size:0.72rem;color:#8B85A0;'>"
                f"🌿 {proj['branch']}</span>"
                f"<div style='font-size:0.72rem;margin-top:2px;'>{stage_summary}</div>"
                f"</div>"
                f"<span style='font-size:0.72rem;font-weight:700;color:{lock_color};'>"
                f"{lock}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
        small_spacer()

    # ── Profile Reset ─────────────────────────────────────────────────────────
    large_spacer()
    st.markdown(
        "<div style='font-size:0.95rem;font-weight:700;color:#221C33;"
        "margin-bottom:0.6rem;'>🔄 Reset All Deployments</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div style="background:#FEF3E4;border:1px solid #F79009;border-radius:10px;
                    padding:12px 16px;margin-bottom:12px;">
          <div style="display:flex;align-items:center;gap:10px;">
            <span style="font-size:1.3rem;">⚠️</span>
            <div style="color:#B54708;font-size:0.85rem;">
              <b>Destructive action.</b> Resets all component deployment statuses to zero,
              clears all job logs, and resets the entire platform state. This cannot be undone.
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    confirm = st.checkbox(
        "I understand this will reset all deployment statuses to zero",
        key="confirm_profile_reset",
    )
    if st.button(
        "🗑️ Reset All to Zero",
        type="primary",
        disabled=not confirm,
        key="profile_reset_btn",
    ):
        # Clear all session state keys related to deployments and jobs
        keys_to_clear = [
            "cluster_wf_status", "cluster_workflow_id", "cluster_log_lines",
            "cluster_verify_result", "cluster_nodes_data", "cluster_inv_loaded",
            "gitlab_job_id", "longhorn_job_id", "argocd_job_id", 
            "monitoring_job_id", "sonarqube_job_id",
        ]
        for k in keys_to_clear:
            st.session_state.pop(k, None)
        st.session_state.confirm_profile_reset = False

        # Reset all component states via backend by calling reset endpoint
        try:
            _req.post(f"{BASE_URL}/deploy/reset", params={"owner": username}, timeout=5)
            st.success("● All deployment statuses reset to zero. Platform is ready for fresh deployment.")
        except Exception as e:
            st.warning(f"Session state cleared, but backend reset may have failed: {e}")
        
        st.rerun()


def _stage_color(status: str) -> str:
    return {
        "pending": "#9CA3AF",
        "running": "#3B82F6",
        "success": "#12B76A",
        "failed":  "#EF4444",
    }.get(status, "#9CA3AF")
