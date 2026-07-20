"""
page_modules/gitlab.py
-----------------------
GitLab page — real component status + deploy button + live logs.
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, status_badge, console_logs, small_spacer, large_spacer, render_node_selector, get_selected_node
from utils.api_client import deploy_component, get_component, get_job_logs, assign_deployment_node, get_component_ip, get_gitlab_credentials


def _status_banner(comp):
    status = comp["status"]
    job_id = comp.get("last_job_id") or "—"
    updated = comp.get("last_updated") or "—"

    if status == "deployed":
        st.markdown(
            "<div style='background:#E7F9F0;border:1px solid #12B76A;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            "<b style='color:#0D9456;'>GitLab is deployed</b>"
            "</div>", unsafe_allow_html=True)
    elif status == "running":
        st.markdown(
            "<div style='background:#EFF6FF;border:1px solid #3B82F6;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            "<b style='color:#1D4ED8;'>Deployment in progress…</b>"
            "</div>", unsafe_allow_html=True)
    elif status == "failed":
        st.markdown(
            "<div style='background:#FEF2F2;border:1px solid #EF4444;border-radius:10px;"
            "padding:12px;margin-bottom:1rem;'>"
            "<b style='color:#DC2626;'>Last deployment failed</b>"
            "</div>", unsafe_allow_html=True)


def _render_access_section():
    """Show GitLab access button + user credentials after successful deployment."""
    ip = get_component_ip("gitlab")

    st.markdown("### 🦊 Access GitLab")

    # ── Access button ─────────────────────────────────────────────────────
    st.link_button("Open GitLab UI", f"http://{ip}", type="primary", use_container_width=True)

    st.markdown(
        f"<div style='background:#F8F9FA;padding:0.8rem 1rem;border-radius:8px;"
        f"border:1px solid #E9ECEF;text-align:center;margin-bottom:1rem;font-size:0.85rem;'>"
        f"<b>Registry URL:</b> <code>http://{ip}:5050</code>"
        f"</div>",
        unsafe_allow_html=True,
    )

    # ── User credentials ──────────────────────────────────────────────────
    try:
        creds = get_gitlab_credentials()
        gl_user = creds.get("username", "—")
        gl_pass = creds.get("gitlab_password")

        st.markdown(
            "<div style='background:#FFFFFF;border:1px solid #E0D8F5;border-radius:12px;"
            "padding:1.2rem 1.4rem;margin-bottom:1rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;margin-bottom:0.8rem;'>"
            "🔑 Your GitLab Credentials</div>",
            unsafe_allow_html=True,
        )

        c1, c2 = st.columns(2)
        with c1:
            st.markdown(
                f"<div style='font-size:0.82rem;color:#8B85A0;margin-bottom:2px;'>Username</div>"
                f"<div style='font-size:0.95rem;font-weight:600;color:#221C33;'>{gl_user}</div>",
                unsafe_allow_html=True,
            )
        with c2:
            if gl_pass:
                st.markdown(
                    f"<div style='font-size:0.82rem;color:#8B85A0;margin-bottom:2px;'>Temporary Password</div>"
                    f"<div style='font-size:0.95rem;font-weight:600;color:#221C33;'>"
                    f"<code style='background:#F0EBFF;padding:3px 8px;border-radius:6px;'>{gl_pass}</code></div>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    "<div style='font-size:0.82rem;color:#8B85A0;margin-bottom:2px;'>Temporary Password</div>"
                    "<div style='font-size:0.85rem;color:#B54708;'>Not provisioned yet — "
                    "credentials are generated automatically after deployment.</div>",
                    unsafe_allow_html=True,
                )

        st.markdown(
            "<div style='font-size:0.78rem;color:#8B85A0;margin-top:0.6rem;line-height:1.4;'>"
            "⚠️ You will be prompted to change this password on first login.</div>"
            "</div>",
            unsafe_allow_html=True,
        )

    except Exception:
        st.info("GitLab credentials will appear here once provisioning completes.")


# ── main page ─────────────────────────────────────────────────────────────────

def render_gitlab():
    page_header("GitLab", "Deploy your self-hosted Git server with built-in CI/CD and Runner", icon="🦊")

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
    _, c3 = st.columns([3, 1])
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

    # ── component access (if deployed) ────────────────────────────────────────
    if status == "deployed":
        _render_access_section()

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
