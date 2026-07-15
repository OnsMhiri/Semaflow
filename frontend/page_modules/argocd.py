"""
pages/argocd.py
---------------
ArgoCD application controller and GitOps management.
"""

import streamlit as st
import plotly.graph_objects as go
import mock_data as md
from components import page_header, metric_card, status_badge, console_logs
from components.charts import styled_chart
from theme import PURPLE, GREEN


def render_argocd():
    """Render the ArgoCD management page."""
    page_header("ArgoCD Application Controller")
    
    # Deploy Button and Web UI
    col1, col2, col3 = st.columns([3, 1, 1])
    with col2:
        # Check if deployed
        if st.session_state.get("argocd_deployed", False):
            if st.button("🌐 Open Web UI", type="secondary", use_container_width=True):
                st.markdown(
                    '<a href="https://argocd.ops.internship.dev" target="_blank" style="display:none;">Open</a>',
                    unsafe_allow_html=True
                )
                st.info("🌐 Opening ArgoCD UI: https://argocd.ops.internship.dev")
        else:
            st.markdown('<div style="height:38px;"></div>', unsafe_allow_html=True)
    
    with col3:
        if not st.session_state.get("argocd_deployed", False):
            if st.button("🚀 Deploy ArgoCD", type="primary", use_container_width=True):
                st.session_state.argocd_deployed = True
                st.success("✓ ArgoCD deployed successfully")
                st.rerun()
        else:
            st.markdown(f'{status_badge("Deployed")}', unsafe_allow_html=True)
    
    st.markdown("<div style='margin-bottom:1.5rem;'></div>", unsafe_allow_html=True)

    # Top Metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        metric_card(title="Total Applications", value="24")
    
    with col2:
        metric_card(
            title="Health Status",
            value="22",
            badge_text="Healthy",
            badge_kind="green"
        )
    
    with col3:
        metric_card(
            title="Sync Status",
            value="3",
            badge_text="Out of Sync",
            badge_kind="red"
        )
    
    with col4:
        metric_card(title="Clusters Connected", value="06")

    st.markdown("####")
    
    left, right = st.columns([1, 1.6])
    apps = md.argocd_apps()
    
    # Left column - Application Registry
    with left:
        st.markdown('<div class="sf-card-title">Application Registry</div>', unsafe_allow_html=True)
        st.caption("Select an application to view details")
        
        selected = st.selectbox(
            "Applications",
            apps["Application"].tolist(),
            label_visibility="collapsed"
        )
        
        st.markdown("####")
        
        for _, row in apps.iterrows():
            is_selected = row["Application"] == selected
            
            health_kind = "green" if row["Health"] == "Healthy" else "red"
            sync_kind = "green" if row["Sync"] == "Synced" else "red"
            
            bg_color = "#F6F3FC" if is_selected else "transparent"
            
            st.markdown(
                f'<div style="background:{bg_color};padding:8px 12px;border-radius:8px;margin-bottom:8px;">'
                f'<b>{row["Application"]}</b><br>'
                f'<span class="sf-metric-sub">{row["Cluster"]}</span><br>'
                f'<div style="margin-top:6px;">'
                f'{status_badge(row["Health"])} '
                f'{status_badge(row["Sync"])}'
                f'</div></div>',
                unsafe_allow_html=True
            )

    # Right column - Application Details
    with right:
        row = apps[apps["Application"] == selected].iloc[0]
        
        st.markdown(f'<div class="sf-card">', unsafe_allow_html=True)
        st.markdown(f'### {row["Application"]}')
        st.caption(f'🔗 github.com/org/{row["Application"]}.git')
        
        col1, col2 = st.columns(2)
        with col1:
            st.button("🔄 Sync", type="primary", use_container_width=True)
        with col2:
            st.button("🗑️ Delete", use_container_width=True)
        
        st.markdown('</div>', unsafe_allow_html=True)
        
        st.markdown("####")
        st.markdown('<div class="sf-card-title">Resource Topology</div>', unsafe_allow_html=True)
        
        # Simple topology visualization
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=[0, 1, 2, 2, 2],
            y=[1, 1, 2, 1, 0],
            mode="markers+text",
            text=[row["Application"], "deployment", "pod-1", "service", "endpoints"],
            textposition="top center",
            marker=dict(size=25, color=[PURPLE, "#B9A8ED", GREEN, "#B9A8ED", "#B9A8ED"]),
        ))
        
        # Draw connections
        for a, b in [(0, 1), (1, 2), (1, 3), (3, 4)]:
            x_coords = [0, 1, 2, 2, 2]
            y_coords = [1, 1, 2, 1, 0]
            fig.add_shape(
                type="line",
                x0=x_coords[a], y0=y_coords[a],
                x1=x_coords[b], y1=y_coords[b],
                line=dict(color="#D9CCF5", width=2)
            )
        
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        st.plotly_chart(styled_chart(fig, 220), use_container_width=True, config={"displayModeBar": False})
        
        st.markdown("####")
        console_logs(md.argocd_sync_events(), max_height=200, title="Recent Sync Events")
