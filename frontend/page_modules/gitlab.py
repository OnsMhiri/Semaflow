"""
pages/gitlab.py
---------------
GitLab instance control and CI/CD pipeline management.
"""

import streamlit as st
import mock_data as md
from components import page_header, status_badge, console_logs, small_spacer, large_spacer, render_table
from components.charts import create_bar_chart
from theme import PURPLE


def render_gitlab():
    """Render the GitLab management page."""
    page_header("GitLab Instance")
    
    col1, col2, col3 = st.columns([3, 1, 1])
    with col2:
        # Check if deployed
        if st.session_state.get("gitlab_deployed", False):
            if st.button("🌐 Open Web UI", type="secondary", use_container_width=True):
                st.info("🌐 Opening GitLab: https://gitlab.ops.internship.dev")
        else:
            st.markdown('<div style="height:38px;"></div>', unsafe_allow_html=True)
    
    with col3:
        if not st.session_state.get("gitlab_deployed", False):
            if st.button("🚀 Deploy GitLab", type="primary", use_container_width=True):
                st.session_state.gitlab_deployed = True
                st.success("✓ GitLab deployed successfully")
                st.rerun()
        else:
            st.markdown(f'{status_badge("Deployed")}', unsafe_allow_html=True)

    large_spacer()
    
    col1, col2 = st.columns([1.2, 1])
    
    # Left column - Deployment Status
    with col1:
        st.markdown(
            '<div class="sf-card">'
            f'<div class="sf-card-title">Status {status_badge("Stable")}</div>'
            '<div style="display:flex;gap:32px;margin-top:16px;">'
            '<div><div class="sf-metric-sub">Uptime</div>'
            '<div class="sf-metric-value" style="font-size:1.3rem;">99.98%</div></div>'
            '<div><div class="sf-metric-sub">Replicas</div>'
            '<div class="sf-metric-value" style="font-size:1.3rem;">3/3</div></div>'
            '<div><div class="sf-metric-sub">Memory</div>'
            '<div class="sf-metric-value" style="font-size:1.3rem;">4.2 GB</div></div>'
            '</div></div>',
            unsafe_allow_html=True
        )
        
        st.markdown('<div class="sf-card-title" style="margin-top:1rem;">Activity</div>', unsafe_allow_html=True)
        small_spacer()
        df = md.deployment_activity()
        fig = create_bar_chart(df, "Day", "Production", PURPLE, 160)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    
    # Right column - Repository Info
    with col2:
        st.markdown(
            '<div class="sf-card">'
            '<div class="sf-card-title">Repository</div>'
            '<div class="sf-metric-sub" style="margin-top:12px;">URL</div>'
            '<code style="font-size:0.85rem;">gitlab.com/devops/infra-as-code</code>'
            '<div style="margin-top:14px;" class="sf-metric-sub">Branch</div>'
            f'<div style="margin-top:4px;"><b>🌿 main</b> {status_badge("PROTECTED")}</div>'
            '<div style="margin-top:14px;" class="sf-metric-sub">Latest Commit</div>'
            '<div style="margin-top:4px;"><b>#7a2c61</b></div>'
            '<div style="font-size:0.88rem;margin-top:4px;">feat: add argo templates</div>'
            '<div class="sf-metric-sub" style="margin-top:4px;">2 hours ago</div>'
            '</div>',
            unsafe_allow_html=True
        )

    large_spacer()
    
    # CI Jobs Table
    st.markdown('<div class="sf-card-title">Recent CI Jobs</div>', unsafe_allow_html=True)
    small_spacer()
    jobs = md.gitlab_ci_jobs()
    render_table(jobs, status_columns=["Status"])

    large_spacer()
    
    # Runner Logs
    console_logs(md.gitlab_runner_logs(), max_height=200, title="Runner Logs")
