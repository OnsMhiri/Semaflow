"""
page_modules/projects.py
-------------------------
Projects page — per-user isolation, integrated with real GitLab.

When GitLab is deployed, the user selects from their real GitLab repos.
Pipeline status is fetched live from GitLab CI/CD API.
"""

import requests as _requests
import streamlit as st

from components import page_header, small_spacer, large_spacer
from utils.api_client import (
    list_projects as _api_list_projects,
    create_project as _api_create_project,
    protect_branch as _api_protect_branch,
    list_gitlab_projects as _api_list_gitlab_projects,
    get_gitlab_pipelines as _api_get_pipelines,
    get_gitlab_pipeline_jobs as _api_get_jobs,
    get_gitlab_project_branches as _api_get_branches,
    update_project_branch as _api_update_project_branch,
    get_component,
)


# ── colours ───────────────────────────────────────────────────────────────────

_PIPELINE_COLOR = {
    "success":  "#12B76A",
    "passed":   "#12B76A",
    "failed":   "#EF4444",
    "running":  "#3B82F6",
    "pending":  "#F79009",
    "canceled": "#9CA3AF",
    "skipped":  "#9CA3AF",
    "created":  "#8B85A0",
    "manual":   "#7C3AED",
}
_PIPELINE_ICON = {
    "success":  "✅",
    "passed":   "✅",
    "failed":   "❌",
    "running":  "🔄",
    "pending":  "⏳",
    "canceled": "⊘",
    "skipped":  "⏭️",
    "created":  "🆕",
    "manual":   "👤",
}


# ── helpers ───────────────────────────────────────────────────────────────────

def _gitlab_deployed() -> bool:
    """Check if GitLab is deployed."""
    try:
        comp = get_component("gitlab")
        return comp.get("status") == "deployed"
    except Exception:
        return False


# ── main page ─────────────────────────────────────────────────────────────────

def render_projects():
    username = st.session_state.get("username", "")

    page_header(
        "Projects",
        "Link your GitLab repositories and monitor CI/CD pipelines in real time",
        icon="📁",
    )

    gitlab_ok = _gitlab_deployed()

    if not gitlab_ok:
        st.warning(
            "**GitLab is not deployed yet.** Deploy it from the **GitLab** page "
            "to enable project management and live pipeline tracking.",
            icon="ℹ️",
        )

    # ── Workflow guide ────────────────────────────────────────────────────────
    with st.expander("📖 How does this page work?", expanded=False):
        st.markdown(
            """
            <div style='font-size:0.88rem;color:#3A3455;line-height:1.7;'>
            <b>This page is your CI/CD control center.</b> After deploying GitLab, ArgoCD, and other tools, follow this workflow:
            <ol style='margin-top:0.5rem;'>
            <li><b>Create a repo</b> in your GitLab account (via the GitLab UI).</li>
            <li><b>Clone it locally</b>, add your application code, a <code>.gitlab-ci.yml</code>, Kubernetes manifests, and ArgoCD config files.</li>
            <li><b>Push</b> your code to GitLab — this triggers the CI/CD pipeline automatically.</li>
            <li><b>Come back here</b> and link that repository to your platform by selecting it from the dropdown below.</li>
            <li><b>Monitor everything</b> — see live pipeline status, job stages, success/failure rates, all from this single page.</li>
            </ol>
            </div>
            """,
            unsafe_allow_html=True,
        )

    small_spacer()

    # ── 1. Link a GitLab Repository ───────────────────────────────────────────
    st.markdown(
        "<div style='font-weight:700;font-size:1rem;color:#221C33;"
        "margin-bottom:0.6rem;'>🔗 Link a GitLab Repository</div>",
        unsafe_allow_html=True,
    )

    # Fetch user's real GitLab projects for the dropdown
    gl_projects = []
    if gitlab_ok:
        try:
            gl_projects = _api_list_gitlab_projects(username)
        except Exception:
            pass

    with st.form("new_project_form", clear_on_submit=True):
        if gl_projects:
            # Build display labels for selectbox
            gl_options = {
                f"{p['path_with_namespace']}": p for p in gl_projects
            }
            selected_key = st.selectbox(
                "Select a GitLab Repository",
                options=["— Select a repository —"] + list(gl_options.keys()),
            )

            if selected_key and selected_key != "— Select a repository —":
                selected_gl = gl_options[selected_key]
                p_name = selected_gl["name"]
                p_repo = selected_gl["http_url_to_repo"]
                p_gl_id = selected_gl["id"]
                default_branch = selected_gl.get("default_branch", "main")

                # Fetch branches for this repository
                available_branches = [default_branch]
                try:
                    from utils.api_client import get_gitlab_project_branches
                    branches_data = get_gitlab_project_branches(p_gl_id)
                    available_branches = [b["name"] for b in branches_data]
                    # Ensure default branch is first in the list
                    if default_branch in available_branches:
                        available_branches.remove(default_branch)
                        available_branches.insert(0, default_branch)
                except Exception:
                    available_branches = [default_branch]

                # Branch selection dropdown
                p_branch = st.selectbox(
                    "Select Branch to Track",
                    options=available_branches,
                    help=f"Default branch: {default_branch}. Select which branch to track for CI/CD pipelines.",
                )

                st.markdown(
                    f"<div style='background:#F8F5FF;border:1px solid #E0D8F5;"
                    f"border-radius:8px;padding:0.7rem 1rem;margin-bottom:0.5rem;"
                    f"font-size:0.85rem;color:#5A5278;'>"
                    f"<b>Repo:</b> <code>{p_repo}</code> &nbsp;·&nbsp; "
                    f"<b>GitLab ID:</b> {p_gl_id}"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            else:
                p_name = p_repo = p_branch = ""
                p_gl_id = None
        else:
            # Fallback: manual input if GitLab not deployed or no projects
            r1c1, r1c2 = st.columns(2)
            with r1c1:
                p_name = st.text_input("Project Name", placeholder="my-app")
            with r1c2:
                p_repo = st.text_input(
                    "Repository URL",
                    placeholder="http://<gitlab-ip>/group/repo.git",
                )
            p_branch = st.text_input("Default Branch", value="main")
            p_gl_id = None

        # Branch protection section with clear UI
        st.markdown(
            "<div style='background:#FFF7EB;border:1px solid #F79009;border-left:4px solid #F79009;"
            "border-radius:8px;padding:0.8rem 1rem;margin-top:0.8rem;margin-bottom:0.5rem;'>"
            "<div style='font-size:0.88rem;font-weight:700;color:#DC6803;margin-bottom:0.3rem;'>"
            "🔒 Branch Protection Settings</div>"
            "<div style='font-size:0.8rem;color:#B54708;line-height:1.5;'>"
            "Branch protection prevents force pushes and ensures code review. "
            "This setting will be applied immediately after linking the repository."
            "</div></div>",
            unsafe_allow_html=True,
        )

        p_protect = st.toggle(
            "Enable branch protection on GitLab",
            value=False,
            help=(
                "When enabled, the selected branch will be protected:\n"
                "• Prevents force pushes\n"
                "• Prevents deletion\n"
                "• Can require merge request approval (configurable in GitLab)\n\n"
                "You can change this setting later from the project management controls."
            ),
        )

        submitted = st.form_submit_button(
            "Link Repository", type="primary", use_container_width=True
        )

    if submitted:
        if not p_name or not p_repo:
            st.warning("Please select a GitLab repository or fill in the project details.")
        else:
            try:
                proj = _api_create_project({
                    "name":              p_name.strip(),
                    "repo_url":          p_repo.strip(),
                    "branch":            p_branch.strip() or "main",
                    "gitlab_project_id": p_gl_id,
                    "protect_branch":    p_protect,
                    "owner":             username,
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

    # ── 2. Tracked Repositories ─────────────────────────────────────────────
    st.markdown(
        "<div style='font-weight:700;font-size:1rem;color:#221C33;"
        "margin-bottom:0.6rem;'>📋 Tracked Repositories</div>",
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
            "No repositories linked yet.<br>"
            "<span style='font-size:0.8rem;'>Create a repo in GitLab, push your code, then link it above to start tracking.</span>"
            "</div>",
            unsafe_allow_html=True,
        )
        return
        
    _render_analytics(projects, gitlab_ok)

    for proj in sorted(projects, key=lambda p: p.get("created_at", ""), reverse=True):
        _render_project_card(proj, username, gitlab_ok)


def _render_analytics(projects, gitlab_ok):
    if not gitlab_ok or not projects:
        return
        
    st.markdown("<div style='font-weight:700;font-size:1rem;color:#221C33;margin-bottom:0.6rem;'>📊 Pipeline Analytics</div>", unsafe_allow_html=True)
    
    # Aggregate data
    total_projects = len(projects)
    pipeline_counts = {"success": 0, "failed": 0, "running": 0, "pending": 0, "canceled": 0, "skipped": 0, "manual": 0}
    total_pipelines = 0
    
    # We fetch up to 10 recent pipelines per project for the summary
    with st.spinner("Aggregating CI/CD metrics..."):
        for proj in projects:
            gl_pid = proj.get("gitlab_project_id")
            if gl_pid:
                try:
                    pipelines = _api_get_pipelines(gl_pid, per_page=10)
                    for pl in pipelines:
                        status = pl.get("status", "unknown")
                        if status in pipeline_counts:
                            pipeline_counts[status] += 1
                        total_pipelines += 1
                except Exception:
                    pass
                
    if total_pipelines == 0:
        st.info("No pipeline data available yet. Push a `.gitlab-ci.yml` file to your repositories to trigger CI/CD.")
        large_spacer()
        return
        
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Projects", total_projects)
    c2.metric("Pipelines Evaluated", total_pipelines)
    c3.metric("Successful", pipeline_counts["success"])
    c4.metric("Failed", pipeline_counts["failed"])
    
    small_spacer()
    
    chart_data = {
        "Passed": [pipeline_counts["success"]],
        "Failed": [pipeline_counts["failed"]],
        "Running/Pending": [pipeline_counts["running"] + pipeline_counts["pending"]],
    }
    
    st.bar_chart(chart_data, height=200)
    large_spacer()


# ── branch management helper ──────────────────────────────────────────────────

def _render_branch_management(proj: dict, current_user: str, gitlab_ok: bool):
    """
    Allow the user to change the tracked branch for this project.
    Fetches the live branch list from GitLab if possible.
    """
    pid = proj["id"]
    gl_pid = proj.get("gitlab_project_id")
    current_branch = proj.get("branch", "main")

    st.markdown(
        "<div style='background:#F0F7FF;border:1px solid #3B82F6;border-left:4px solid #3B82F6;"
        "border-radius:8px;padding:0.8rem 1rem;margin-bottom:0.8rem;'>"
        "<div style='font-size:0.88rem;font-weight:700;color:#1D4ED8;margin-bottom:0.3rem;'>"
        "🌿 Change Tracked Branch</div>"
        "<div style='font-size:0.8rem;color:#2563EB;line-height:1.5;'>"
        "Switch which branch this project monitors for CI/CD pipelines. "
        "This does not delete or affect any branches in GitLab."
        "</div></div>",
        unsafe_allow_html=True,
    )

    # Fetch live branches from GitLab
    available_branches = [current_branch]
    if gl_pid and gitlab_ok:
        try:
            branches_data = _api_get_branches(gl_pid)
            if branches_data:
                # Mark which branches are protected in GitLab
                available_branches = []
                for b in branches_data:
                    label = b["name"]
                    if b.get("default"):
                        label += " ⭐ (default)"
                    elif b.get("protected"):
                        label += " 🔒"
                    available_branches.append(label)
                # Ensure current branch is included
                raw_names = [b["name"] for b in branches_data]
                if current_branch not in raw_names:
                    available_branches.insert(0, f"{current_branch} (current)")
            else:
                available_branches = [current_branch]
        except Exception:
            available_branches = [current_branch]

    branch_change_key = f"branch_sel_{pid}"
    selected_label = st.selectbox(
        "Select a branch to track",
        options=available_branches,
        index=0,
        key=branch_change_key,
        help="Choose which branch's pipelines to display.",
    )

    # Extract the branch name from the label (strip annotations)
    selected_branch = selected_label.split(" ⭐")[0].split(" 🔒")[0].split(" (current)")[0].strip()

    if selected_branch and selected_branch != current_branch:
        if st.button(
            "✅ Update Tracked Branch",
            key=f"update_branch_{pid}",
            type="primary",
            use_container_width=True,
        ):
            try:
                result = _api_update_project_branch(pid, selected_branch)
                st.success(f"🌿 Now tracking branch **{result['branch']}**.")
                st.rerun()
            except _requests.ConnectionError:
                st.error("Cannot reach the backend.")
            except Exception as e:
                st.error(f"Failed to update branch: {str(e)}")
    elif selected_branch == current_branch:
        st.caption("✓ This branch is currently being tracked.")


# ── branch protection helper ──────────────────────────────────────────────────

def _render_branch_protection(proj: dict, gitlab_ok: bool):
    """
    Enable or disable GitLab branch protection for the project's tracked branch.
    """
    pid = proj["id"]
    gl_pid = proj.get("gitlab_project_id")
    protected = proj.get("branch_protected", False)
    branch = proj.get("branch", "main")

    lock_icon = "🔒" if protected else "🔓"
    lock_color = "#12B76A" if protected else "#9CA3AF"
    lock_label = "Protected" if protected else "Unprotected"

    st.markdown(
        "<div style='background:#F8F5FF;border:1px solid #E0D8F5;border-radius:8px;"
        "padding:1rem 1.2rem;margin-bottom:0.8rem;'>"
        "<div style='font-size:0.88rem;font-weight:700;color:#221C33;margin-bottom:0.5rem;'>"
        "🔒 Branch Protection</div>"
        "<div style='font-size:0.8rem;color:#5A5278;line-height:1.6;margin-bottom:0.6rem;'>"
        f"<b>Branch:</b> <code>{branch}</code><br>"
        f"<b>Current Status:</b> <span style='color:{lock_color};font-weight:600;'>{lock_label}</span><br><br>"
        "When enabled, branch protection in GitLab:<br>"
        "• Prevents force pushes and deletion<br>"
        "• Requires merge requests for changes<br>"
        "• Can enforce code review policies"
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        if not protected:
            if st.button(
                "🔒 Enable Protection",
                key=f"protect_{pid}",
                type="primary",
                use_container_width=True,
                help=f"Protect the branch '{branch}' in GitLab to prevent force pushes and deletion.",
            ):
                try:
                    res = _api_protect_branch(pid)
                    if res.get("error"):
                        st.error(f"GitLab API error: {res['error']}")
                    else:
                        st.success(f"✅ Branch **{res['branch']}** is now protected on GitLab.")
                        st.rerun()
                except _requests.ConnectionError:
                    st.error("Cannot reach the backend.")
                except Exception as e:
                    st.error(f"Failed to protect branch: {str(e)}")
    with col2:
        if protected:
            if st.button(
                "🔓 Disable Protection",
                key=f"unprotect_{pid}",
                type="secondary",
                use_container_width=True,
                help=f"Remove protection from the branch '{branch}' in GitLab.",
            ):
                try:
                    res = _api_protect_branch(pid)
                    if res.get("error"):
                        st.error(f"GitLab API error: {res['error']}")
                    else:
                        st.warning(f"⚠️ Branch **{res['branch']}** protection removed.")
                        st.rerun()
                except _requests.ConnectionError:
                    st.error("Cannot reach the backend.")
                except Exception as e:
                    st.error(f"Failed to unprotect branch: {str(e)}")

    if protected:
        st.caption(
            f"✅ **{branch}** is currently protected. "
            "It cannot be force-pushed or deleted without additional permissions."
        )
    else:
        st.caption(
            f"🔓 **{branch}** is currently unprotected. "
            "Enable protection above to prevent force pushes and ensure code review."
        )


# ── project card ──────────────────────────────────────────────────────────────

def _render_project_card(proj: dict, current_user: str, gitlab_ok: bool):
    pid        = proj["id"]
    gl_pid     = proj.get("gitlab_project_id")
    protected  = proj.get("branch_protected", False)
    created    = proj.get("created_at", "")[:10]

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
        f"</div></div>",
        unsafe_allow_html=True,
    )

    # ── Live pipeline status from GitLab ──────────────────────────────────
    if gl_pid and gitlab_ok:
        try:
            pipelines = _api_get_pipelines(gl_pid, per_page=5)
            if pipelines:
                st.markdown(
                    "<div style='font-size:0.82rem;font-weight:700;color:#5A5278;"
                    "margin-top:0.5rem;margin-bottom:0.3rem;'>Recent Pipelines</div>",
                    unsafe_allow_html=True,
                )

                for pl in pipelines[:5]:
                    pl_status = pl.get("status", "unknown")
                    pl_color = _PIPELINE_COLOR.get(pl_status, "#9CA3AF")
                    pl_icon = _PIPELINE_ICON.get(pl_status, "❓")
                    pl_ref = pl.get("ref", "—")
                    pl_sha = pl.get("sha", "")[:8]
                    pl_id = pl.get("id", "—")
                    pl_url = pl.get("web_url", "")

                    st.markdown(
                        f"<div style='display:flex;align-items:center;gap:8px;"
                        f"padding:6px 10px;margin-bottom:4px;background:{pl_color}08;"
                        f"border:1px solid {pl_color}30;border-radius:8px;font-size:0.8rem;'>"
                        f"<span>{pl_icon}</span>"
                        f"<span style='font-weight:600;color:{pl_color};min-width:70px;'>"
                        f"{pl_status.upper()}</span>"
                        f"<span style='color:#8B85A0;'>#{pl_id}</span>"
                        f"<span style='color:#5A5278;'>🌿 {pl_ref}</span>"
                        f"<code style='font-size:0.7rem;color:#B8B2CE;'>{pl_sha}</code>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

                    # Show jobs for the latest pipeline
                    if pl == pipelines[0]:
                        try:
                            jobs = _api_get_jobs(gl_pid, pl_id)
                            if jobs:
                                # Group by stage, show in order
                                job_cols = st.columns(min(len(jobs), 6))
                                for col, job in zip(job_cols, reversed(jobs)):
                                    j_status = job.get("status", "unknown")
                                    j_color = _PIPELINE_COLOR.get(j_status, "#9CA3AF")
                                    j_icon = _PIPELINE_ICON.get(j_status, "❓")
                                    with col:
                                        st.markdown(
                                            f"<div style='text-align:center;padding:6px 2px;"
                                            f"background:{j_color}12;border:1px solid {j_color}35;"
                                            f"border-radius:8px;'>"
                                            f"<div style='font-size:0.9rem;'>{j_icon}</div>"
                                            f"<div style='font-size:0.7rem;font-weight:700;"
                                            f"color:{j_color};'>{job.get('stage', '').upper()}</div>"
                                            f"<div style='font-size:0.6rem;color:#9CA3AF;'>"
                                            f"{j_status}</div>"
                                            f"</div>",
                                            unsafe_allow_html=True,
                                        )
                        except Exception:
                            pass
            else:
                st.markdown(
                    "<div style='font-size:0.82rem;color:#8B85A0;margin-top:0.4rem;'>"
                    "No pipeline runs yet. Push a commit with a <code>.gitlab-ci.yml</code> "
                    "to trigger your first pipeline.</div>",
                    unsafe_allow_html=True,
                )
        except Exception:
            st.markdown(
                "<div style='font-size:0.82rem;color:#B54708;margin-top:0.4rem;'>"
                "Could not fetch pipeline data from GitLab.</div>",
                unsafe_allow_html=True,
            )
    elif not gl_pid:
        st.markdown(
            "<div style='font-size:0.82rem;color:#8B85A0;margin-top:0.4rem;'>"
            "This project is not linked to a GitLab repository.</div>",
            unsafe_allow_html=True,
        )

    st.markdown("</div>", unsafe_allow_html=True)

    # controls expander — branch management + protection
    with st.expander(f"⚙️ Manage — {proj['name']}"):
        # ── Section: Change Tracked Branch ────────────────────────────────
        _render_branch_management(proj, current_user, gitlab_ok)

        small_spacer()

        # ── Section: Branch Protection ────────────────────────────────────
        _render_branch_protection(proj, gitlab_ok)

    small_spacer()
