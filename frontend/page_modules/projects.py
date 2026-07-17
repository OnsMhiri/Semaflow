"""
page_modules/projects.py
-------------------------
Projects page — per-user isolation.

Each user only sees and manages their own projects.
The logged-in username (st.session_state.username) is passed
as the owner on create and as a filter on list.

Sections:
  1. New Project form (name, repo URL, branch, stages, protect toggle)
  2. My Projects history — cards with pipeline stages + branch protection
"""

import requests as _requests
import streamlit as st

from components import page_header, alert_card, small_spacer, large_spacer
from utils.api_client import (
    list_projects as _api_list_projects,
    create_project as _api_create_project,
    protect_branch as _api_protect_branch,
    update_stage as _api_update_stage,
)


# ── colours ───────────────────────────────────────────────────────────────────

_STAGE_COLOR = {
    "pending": "#9CA3AF",
    "running": "#3B82F6",
    "success": "#12B76A",
    "failed":  "#EF4444",
}
_STAGE_ICON = {
    "pending": "⏳",
    "running": "🔄",
    "success": "●",
    "failed":  "○",
}


# ── main page ─────────────────────────────────────────────────────────────────

def render_projects():
    username = st.session_state.get("username", "")

    page_header(
        "Projects",
        f"Your CI/CD pipelines &nbsp;·&nbsp; logged in as <b>{username}</b>",
        icon="📁",
    )

    # ── 1. New Project form ───────────────────────────────────────────────────
    st.markdown(
        "<div style='font-weight:700;font-size:1rem;color:#221C33;"
        "margin-bottom:0.6rem;'>➕ New Project</div>",
        unsafe_allow_html=True,
    )

    with st.form("new_project_form", clear_on_submit=True):
        r1c1, r1c2 = st.columns(2)
        with r1c1:
            p_name = st.text_input("Project Name", placeholder="my-app")
        with r1c2:
            p_repo = st.text_input(
                "Repository URL",
                placeholder="http://<gitlab-ip>/group/repo.git",
            )

        r2c1, r2c2 = st.columns(2)
        with r2c1:
            p_branch = st.text_input("Default Branch", value="main")
        with r2c2:
            p_stages = st.text_input(
                "Pipeline Stages (comma-separated)",
                value="build,test,deploy",
            )

        p_protect = st.toggle(
            "🔒 Protect branch on GitLab after creation",
            value=False,
            help=(
                "Calls the GitLab API to protect this branch immediately. "
                "Requires GitLab to be deployed and its PAT available."
            ),
        )

        submitted = st.form_submit_button(
            "Create Project", type="primary", use_container_width=True
        )

    if submitted:
        if not p_name.strip() or not p_repo.strip():
            st.warning("Project name and repository URL are required.")
        else:
            try:
                stages = [s.strip() for s in p_stages.split(",") if s.strip()]
                proj = _api_create_project({
                    "name":           p_name.strip(),
                    "repo_url":       p_repo.strip(),
                    "branch":         p_branch.strip() or "main",
                    "stages":         stages,
                    "protect_branch": p_protect,
                    "owner":          username,
                })
                st.success(f"● Project **{proj['name']}** created.")

                if p_protect:
                    try:
                        res = _api_protect_branch(proj['id'])
                        if res.get("error"):
                            st.warning(
                                f"Project created but branch protection failed: {res['error']}"
                            )
                        else:
                            st.info(f"🔒 Branch **{res['branch']}** is now protected on GitLab.")
                    except Exception as e:
                        st.warning(f"Branch protection request failed: {e}")

                st.rerun()

            except _requests.HTTPError as e:
                st.error(f"Error: {e.response.json().get('detail', str(e))}")
            except _requests.ConnectionError:
                st.error("Cannot reach the backend.")

    large_spacer()

    # ── 2. My Projects history ────────────────────────────────────────────────
    st.markdown(
        "<div style='font-weight:700;font-size:1rem;color:#221C33;"
        "margin-bottom:0.6rem;'>📋 My Projects</div>",
        unsafe_allow_html=True,
    )

    try:
        projects = _api_list_projects(owner=username)
    except _requests.ConnectionError:
        st.error("Cannot reach the backend.")
        return
    except Exception as e:
        st.error(str(e))
        return

    if not projects:
        st.markdown(
            "<div style='background:#F8F5FF;border:1px solid #E0D8F5;"
            "border-radius:12px;padding:1.4rem;text-align:center;"
            "color:#8B85A0;font-size:0.9rem;'>"
            "You haven't created any projects yet.<br>"
            "<span style='font-size:0.8rem;'>Use the form above to create your first one.</span>"
            "</div>",
            unsafe_allow_html=True,
        )
        return

    for proj in sorted(projects, key=lambda p: p.get("created_at", ""), reverse=True):
        _render_project_card(proj, username)


# ── project card ──────────────────────────────────────────────────────────────

def _render_project_card(proj: dict, current_user: str):
    pid       = proj["id"]
    pipeline  = proj.get("pipeline", [])
    issues    = proj.get("issues", [])
    protected = proj.get("branch_protected", False)
    created   = proj.get("created_at", "")[:10]

    lock_icon  = "🔒" if protected else "🔓"
    lock_color = "#12B76A" if protected else "#9CA3AF"
    lock_label = "Protected" if protected else "Unprotected"

    # header card
    st.markdown(
        f"<div style='background:#fff;border:1px solid #E0D8F5;"
        f"border-radius:14px;padding:1rem 1.2rem 0.6rem;margin-bottom:0.2rem;'>"
        f"<div style='display:flex;justify-content:space-between;"
        f"align-items:flex-start;'>"
        f"<div>"
        f"<span style='font-weight:700;font-size:0.97rem;color:#221C33;'>"
        f"{proj['name']}</span>"
        f"<span style='font-size:0.75rem;color:#B8B2CE;margin-left:8px;'>"
        f"created {created}</span><br>"
        f"<span style='font-size:0.76rem;color:#8B85A0;'>"
        f"🌿 <b>{proj['branch']}</b> &nbsp;·&nbsp; "
        f"<code style='font-size:0.72rem;'>{proj['repo_url']}</code>"
        f"</span>"
        f"</div>"
        f"<div style='display:flex;align-items:center;gap:8px;flex-shrink:0;'>"
        f"<span style='font-size:0.72rem;font-weight:700;color:{lock_color};"
        f"background:{lock_color}18;border:1px solid {lock_color}44;"
        f"border-radius:20px;padding:2px 9px;'>{lock_icon} {lock_label}</span>"
        f"<span style='font-size:0.68rem;color:#C4BFDA;'>#{pid}</span>"
        f"</div></div>",
        unsafe_allow_html=True,
    )

    # pipeline stages row
    if pipeline:
        stage_cols = st.columns(len(pipeline))
        for col, stage in zip(stage_cols, pipeline):
            s_status = stage["status"]
            s_color  = _STAGE_COLOR.get(s_status, "#9CA3AF")
            s_icon   = _STAGE_ICON.get(s_status, "⏳")
            with col:
                st.markdown(
                    f"<div style='text-align:center;padding:7px 2px;"
                    f"background:{s_color}15;border:1px solid {s_color}40;"
                    f"border-radius:9px;margin-top:0.3rem;'>"
                    f"<div style='font-size:0.95rem;'>{s_icon}</div>"
                    f"<div style='font-size:0.72rem;font-weight:700;"
                    f"color:{s_color};'>{stage['name'].upper()}</div>"
                    f"<div style='font-size:0.62rem;color:#9CA3AF;'>{s_status}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    # issues
    for issue in issues:
        alert_card(
            title=issue["title"],
            message=issue["remediation"],
            alert_type="error" if issue["severity"] in ("high", "critical") else "warning",
        )

    st.markdown("</div>", unsafe_allow_html=True)

    # controls expander
    with st.expander(f"⚙️ Manage — {proj['name']}"):
        cc_left, cc_right = st.columns(2)

        # branch protection
        with cc_left:
            st.markdown(
                "<div style='font-size:0.83rem;font-weight:700;color:#221C33;"
                "margin-bottom:0.3rem;'>🔒 Branch Protection</div>",
                unsafe_allow_html=True,
            )
            btn_label = "🔓 Unprotect" if protected else "🔒 Protect"
            if st.button(
                btn_label, key=f"protect_{pid}",
                type="secondary" if protected else "primary",
                use_container_width=True,
            ):
                try:
                    res = _api_protect_branch(pid)
                    if res.get("error"):
                        st.error(f"GitLab: {res['error']}")
                    else:
                        state = "protected" if res["protected"] else "unprotected"
                        st.success(f"Branch **{res['branch']}** is now {state}.")
                        st.rerun()
                except _requests.ConnectionError:
                    st.error("Cannot reach the backend.")
                except Exception as e:
                    st.error(str(e))

        # pipeline stage update
        with cc_right:
            st.markdown(
                "<div style='font-size:0.83rem;font-weight:700;color:#221C33;"
                "margin-bottom:0.3rem;'>🔄 Update Stage</div>",
                unsafe_allow_html=True,
            )
            stage_names = [s["name"] for s in pipeline]
            if stage_names:
                s1, s2 = st.columns(2)
                with s1:
                    sel_stage = st.selectbox(
                        "Stage", stage_names,
                        key=f"sel_stage_{pid}",
                        label_visibility="collapsed",
                    )
                with s2:
                    sel_status = st.selectbox(
                        "Status",
                        ["pending", "running", "success", "failed"],
                        key=f"sel_status_{pid}",
                        label_visibility="collapsed",
                    )
                sel_details = st.text_input(
                    "Details", key=f"sel_details_{pid}",
                    placeholder="optional note…",
                )
                if st.button(
                    "Apply", key=f"apply_{pid}",
                    type="primary", use_container_width=True,
                ):
                    try:
                        _api_update_stage(
                            pid, sel_stage,
                            {"status": sel_status, "details": sel_details},
                        )
                        st.success(f"**{sel_stage}** → {sel_status}")
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
            else:
                st.caption("No stages defined.")
