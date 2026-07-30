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
    deploy_project as _api_deploy_project,
    get_project_app_url as _api_get_project_app_url,
    protect_branch as _api_protect_branch,
    verify_branch_protection as _api_verify_branch_protection,
    update_stage as _api_update_stage,
    get_gitlab_pipeline as _api_get_gitlab_pipeline,
    get_gitlab_branches as _api_get_gitlab_branches,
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
        f"Your isolated workspace to manage code, CI/CD pipelines, and branch protection &nbsp;·&nbsp; logged in as <b>{username}</b>",
        icon="📁",
    )

    # ── 1. New Project form ───────────────────────────────────────────────────
    st.markdown(
        "<div style='font-weight:700;font-size:1rem;color:#221C33;"
        "margin-bottom:0.6rem;'>➕ New Project</div>",
        unsafe_allow_html=True,
    )

    st.info(
        "**How to use this — Step by Step:**\n\n"
        "1️⃣ **Create a repository in GitLab**  \n"
        "   • Go to your GitLab instance and create a new project/repository  \n"
        "   • Copy the repository URL (HTTPS or SSH) once it's created  \n\n"
        "2️⃣ **Push your application code**  \n"
        "   • Clone the repo locally: `git clone <repo-url>`  \n"
        "   • Add your application source code and commit it  \n"
        "   • Create a `.gitlab-ci.yml` file in the root of your repository  \n"
        "   • This file defines your CI/CD pipeline stages (build, test, deploy, etc.)  \n"
        "   • Push everything to GitLab: `git push origin main`  \n\n"
        "3️⃣ **Enter project details below**  \n"
        "   • **Project Name** — a friendly name to identify this project in the dashboard  \n"
        "   • **Repository URL** — paste the GitLab repository URL you copied earlier  \n"
        "   • We will automatically detect branches from your repository  \n"
        "   • If no branches are detected (empty repo), you can type the branch name manually  \n\n"
        "4️⃣ **Create the project**  \n"
        "   • Click **Create Project** to register it in the dashboard  \n"
        "   • This enables you to:  \n"
        "     • Monitor live CI/CD pipeline status from the GitLab API  \n"
        "     • Enforce branch protection (prevent direct pushes to main/master)  \n"
        "     • Optionally configure automatic deployment to Kubernetes via ArgoCD  \n\n"
        "💡 **Tip:** Make sure your GitLab instance is reachable from this dashboard for pipeline monitoring and branch protection features to work."
    )

    # We use a container instead of st.form to allow dynamic fetching of branches
    with st.container():
        r1c1, r1c2 = st.columns(2)
        with r1c1:
            p_name = st.text_input("Project Name", placeholder="my-app", key="new_proj_name")
        with r1c2:
            p_repo = st.text_input(
                "Repository URL",
                placeholder="http://<gitlab-ip>/group/repo.git",
                key="new_proj_repo"
            )

        # Dynamic branch detection
        detected_branches = []
        if p_repo.strip():
            detected_branches = _api_get_gitlab_branches(p_repo.strip())

        if detected_branches:
            p_branch = st.selectbox("Default Branch", detected_branches, key="new_proj_branch_sel")
        else:
            p_branch = st.text_input("Default Branch", value="main", key="new_proj_branch_text", help="Type your default branch if the repository is empty or branches cannot be fetched.")

        p_protect = st.toggle(
            "🔒 Protect branch on GitLab after creation",
            value=False,
            help=(
                "Calls the GitLab API to protect this branch immediately. "
                "Requires GitLab to be deployed, PAT available, and the branch must exist."
            ),
        )

        # ── Deployment Configuration ──
        st.markdown("---")
        st.markdown(
            "<div style='font-weight:600;font-size:0.9rem;color:#221C33;"
            "margin-bottom:0.4rem;'>🚀 ArgoCD Deployment (Optional)</div>",
            unsafe_allow_html=True,
        )
        
        p_deploy_enabled = st.toggle(
            "Enable automatic deployment to Kubernetes",
            value=False,
            help="Automatically configure this project for deployment via ArgoCD",
        )
        
        deployment_config = None
        if p_deploy_enabled:
            dc1, dc2 = st.columns(2)
            with dc1:
                p_app_name = st.text_input(
                    "Application Name",
                    placeholder=p_name.strip() or "my-app",
                    help="Leave empty to use project name",
                    key="deploy_app_name"
                )
                p_namespace = st.text_input(
                    "Namespace",
                    value="default",
                    help="Kubernetes namespace for deployment",
                    key="deploy_namespace"
                )
            with dc2:
                p_port = st.number_input(
                    "Application Port",
                    min_value=1,
                    max_value=65535,
                    value=8000,
                    help="Port your application listens on",
                    key="deploy_port"
                )
                p_target_port = st.number_input(
                    "Container Port (Target Port)",
                    min_value=1,
                    max_value=65535,
                    value=5000,
                    help="Port your application listens on inside the container (commonly 5000 for Flask, 3000 for Node, 8000 for Django)",
                    key="deploy_target_port"
                )
                p_replicas = st.number_input(
                    "Replicas",
                    min_value=1,
                    max_value=10,
                    value=1,
                    help="Number of pod replicas",
                    key="deploy_replicas"
                )
            
            deployment_config = {
                "enabled": True,
                "app_name": p_app_name.strip() if p_app_name.strip() else None,
                "namespace": p_namespace.strip() or "default",
                "port": p_port,
                "target_port": p_target_port,
                "replicas": p_replicas,
                "env_vars": {}
            }

        submitted = st.button("Create Project", type="primary", use_container_width=True)

    if submitted:
        if not p_name.strip() or not p_repo.strip():
            st.warning("Project name and repository URL are required.")
        else:
            try:
                proj_data = {
                    "name":           p_name.strip(),
                    "repo_url":       p_repo.strip(),
                    "branch":         p_branch.strip() or "main",
                    "stages":         [], # stages deprecated
                    "protect_branch": p_protect,
                    "owner":          username,
                }
                
                # Add deployment config if enabled
                if deployment_config:
                    proj_data["deployment"] = deployment_config
                
                proj = _api_create_project(proj_data)
                st.success(f"● Project **{proj['name']}** created.")
                
                if deployment_config:
                    st.info("🚀 Deployment configuration saved. Use 'Deploy' button below to deploy to Kubernetes.")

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

                # Clear inputs from session state after success
                for key in [
                    "new_proj_name", "new_proj_repo", "new_proj_branch_sel", "new_proj_branch_text",
                    "deploy_app_name", "deploy_namespace", "deploy_port", "deploy_replicas"
                ]:
                    if key in st.session_state:
                        del st.session_state[key]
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
    deployment = proj.get("deployment")

    lock_icon  = "🔒" if protected else "🔓"
    lock_color = "#12B76A" if protected else "#9CA3AF"
    lock_label = "Protected" if protected else "Unprotected"
    
    # Deployment status
    deploy_configured = deployment and deployment.get("enabled", False)
    deploy_icon = "🚀" if deploy_configured else ""
    deploy_label = "Deploy Ready" if deploy_configured else ""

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
        f"{'<span style=\"font-size:0.72rem;font-weight:700;color:#7C3AED;background:#7C3AED18;border:1px solid #7C3AED44;border-radius:20px;padding:2px 9px;\">' + deploy_icon + ' ' + deploy_label + '</span>' if deploy_configured else ''}"
        f"<span style='font-size:0.68rem;color:#C4BFDA;'>#{pid}</span>"
        f"</div></div>",
        unsafe_allow_html=True,
    )

    # pipeline refresh button
    col1, col2 = st.columns([8, 1])
    with col2:
        if st.button("🔄", key=f"refresh_pipe_{pid}", help="Refresh live GitLab pipeline"):
            st.session_state[f"gitlab_pipe_{pid}"] = _api_get_gitlab_pipeline(pid)

    live_pipe_data = st.session_state.get(f"gitlab_pipe_{pid}")
    if live_pipe_data is None:
        try:
            live_pipe_data = _api_get_gitlab_pipeline(pid)
            st.session_state[f"gitlab_pipe_{pid}"] = live_pipe_data
        except Exception:
            live_pipe_data = {"error": "Could not connect to backend"}
            
    if live_pipe_data and live_pipe_data.get("error"):
        st.info(f"GitLab Pipeline Status: {live_pipe_data['error']}")
    elif live_pipe_data and live_pipe_data.get("jobs"):
        jobs = live_pipe_data["jobs"]
        st.markdown("<div style='font-size:0.8rem;color:#8B85A0;margin-top:0.4rem;'><b>Live GitLab Pipeline Jobs</b></div>", unsafe_allow_html=True)
        stage_cols = st.columns(len(jobs))
        for col, job in zip(stage_cols, jobs):
            s_status = job.get("status", "pending")
            s_color = _STAGE_COLOR.get(s_status, "#9CA3AF") if s_status in _STAGE_COLOR else "#F59E0B"
            s_icon = _STAGE_ICON.get(s_status, "⏳") if s_status in _STAGE_ICON else "⚡"
            with col:
                st.markdown(
                    f"<div style='text-align:center;padding:7px 2px;"
                    f"background:{s_color}15;border:1px solid {s_color}40;"
                    f"border-radius:9px;margin-top:0.3rem;'>"
                    f"<div style='font-size:0.95rem;'>{s_icon}</div>"
                    f"<div style='font-size:0.72rem;font-weight:700;"
                    f"color:{s_color};'>{job.get('name', 'JOB').upper()}</div>"
                    f"<div style='font-size:0.62rem;color:#9CA3AF;'>{s_status}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
    else:
        st.info("No GitLab pipeline found. Push a .gitlab-ci.yml file to trigger CI.")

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
        # Deployment section (if configured)
        if deploy_configured:
            st.markdown(
                "<div style='font-size:0.83rem;font-weight:700;color:#7C3AED;"
                "margin-bottom:0.5rem;'>🚀 Deployment</div>",
                unsafe_allow_html=True,
            )
            
            dep_info = _api_get_project_app_url(pid)
            app_live_url = dep_info.get("url") if isinstance(dep_info, dict) else None

            dep_col1, dep_col2 = st.columns([2, 1])
            with dep_col1:
                target_port_info = f" → {deployment.get('target_port', deployment.get('port', 8000))}" if deployment.get('target_port') else ""
                st.markdown(
                    f"<div style='font-size:0.75rem;color:#8B85A0;'>"
                    f"<b>Namespace:</b> {deployment.get('namespace', 'default')} &nbsp;·&nbsp; "
                    f"<b>Port:</b> {deployment.get('port', 8000)}{target_port_info} &nbsp;·&nbsp; "
                    f"<b>Replicas:</b> {deployment.get('replicas', 1)}"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                if app_live_url:
                    st.markdown(
                        f"<div style='margin-top:0.4rem;'>"
                        f"<a href='{app_live_url}' target='_blank'>"
                        f"<button style='background-color:#12B76A;border:none;color:white;padding:6px 14px;text-align:center;text-decoration:none;display:inline-block;font-size:13px;font-weight:600;border-radius:6px;cursor:pointer;'>"
                        f"🌐 Open App ({app_live_url})</button></a>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    
                    # Display credentials for deployed app
                    st.markdown("<br>", unsafe_allow_html=True)
                    try:
                        from utils.api_client import get_tool_credentials
                        app_creds = get_tool_credentials(proj['name'])
                        if app_creds and "error" not in app_creds:
                            st.markdown(
                                "<div style='font-size:0.8rem;font-weight:600;color:#221C33;margin-top:0.5rem;margin-bottom:0.3rem;'>🔑 Access Info</div>",
                                unsafe_allow_html=True,
                            )
                            st.markdown(
                                f"<div style='background:#F8F5FF;border:1px solid #E0D8F5;border-radius:8px;padding:0.6rem;font-size:0.75rem;'>"
                                f"<b>URL:</b> {app_creds.get('url', 'N/A')}<br>"
                                f"<b>Namespace:</b> {app_creds.get('namespace', 'N/A')}<br>"
                                f"<b>NodePort:</b> {app_creds.get('node_port', 'N/A')}"
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                    except Exception:
                        pass  # Credentials not available yet or app not found
            with dep_col2:
                if not app_live_url:
                    if st.button(
                        "🚀 Deploy to Kubernetes",
                        key=f"deploy_top_{pid}",
                        type="primary",
                        use_container_width=True,
                    ):
                        try:
                            data = _api_deploy_project(pid, owner=current_user)
                            st.success("✅ Deployment triggered!")
                            with st.expander("📋 Deployment Info"):
                                st.write(f"**Status:** {data.get('status', 'success')}")
                                st.write(f"**App Name:** {data.get('app_name', pid)}")
                                if data.get("job_id"):
                                    st.write(f"**Job ID:** `{data.get('job_id')}`")
                                st.code(data.get("command", data.get("message", "")), language="bash")
                        except _requests.HTTPError as e:
                            detail = e.response.json().get("detail", str(e)) if e.response is not None else str(e)
                            st.error(f"Deployment failed: {detail}")
                        except _requests.ConnectionError:
                            st.error("Cannot reach the backend.")
                        except Exception as e:
                            st.error(f"Deployment error: {str(e)}")
            
            st.markdown("---")
        
        cc_left, cc_right = st.columns(2)

        # branch protection
        with cc_left:
            # Display current status in a card
            status_color = "#E7F9F0" if protected else "#FEF3E4"
            status_border = "#12B76A" if protected else "#F79009"
            status_text_color = "#0D9456" if protected else "#DC6803"
            status_icon = "🔒" if protected else "🔓"
            status_label = "Protected" if protected else "Unprotected"
            
            st.markdown(
                f"<div style='background:{status_color};border:1px solid {status_border};"
                f"border-radius:10px;padding:12px;margin-bottom:0.8rem;'>"
                f"<div style='font-weight:700;color:{status_text_color};font-size:0.9rem;'>"
                f"{status_icon} Branch Protection</div>"
                f"<div style='color:{status_text_color};font-size:0.75rem;margin-top:4px;'>"
                f"Current status: <b>{status_label}</b></div>"
                f"<div style='color:#8B85A0;font-size:0.7rem;margin-top:4px;'>"
                f"Check actual GitLab branch protection status"
                f"</div></div>",
                unsafe_allow_html=True,
            )
            
            # Action buttons
            verify_col1, verify_col2 = st.columns([1, 1])
            
            with verify_col1:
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
            
            with verify_col2:
                if st.button(
                    "🔍 Verify Status", key=f"verify_{pid}",
                    type="secondary",
                    use_container_width=True,
                    help="Check actual GitLab branch protection status"
                ):
                    try:
                        res = _api_verify_branch_protection(pid)
                        if res.get("error"):
                            st.warning(f"⚠️ {res['error']}")
                        else:
                            actual_status = "Protected ✅" if res["protected"] else "Unprotected ❌"
                            if res["synced"]:
                                st.success(f"Branch **{res['branch']}** is **{actual_status}** (synced)")
                            else:
                                st.info(f"Status updated: Branch **{res['branch']}** is **{actual_status}** in GitLab")
                            st.rerun()
                    except _requests.ConnectionError:
                        st.error("Cannot reach the backend.")
                    except Exception as e:
                        st.error(str(e))

        # stage update (only shown if deployment not configured)
        with cc_right:
            if not deploy_configured:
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
