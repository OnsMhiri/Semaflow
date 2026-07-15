"""
pages/projects.py
-----------------
Projects and CI/CD pipeline management.
"""

import streamlit as st
import mock_data as md
from components import page_header, status_badge, alert_card
from components.charts import create_bar_chart
from theme import PURPLE


def render_projects():
    """Render the projects and pipelines page."""
    page_header("CI/CD Pipelines")
    
    col1, col2 = st.columns(2)
    with col1:
        st.button("➕ New Pipeline", type="primary", use_container_width=True)
    with col2:
        st.button("🕐 History", use_container_width=True)

    st.markdown("####")
    
    left, right = st.columns([1.3, 1])
    
    # Left column - Recent Pipeline Runs
    with left:
        st.markdown('<div class="sf-card-title">Recent Runs</div>', unsafe_allow_html=True)
        
        for _, row in md.pipeline_runs().iterrows():
            kind = "green" if row["Status"] == "Passed" else "red"
            
            st.markdown(
                f'<div class="sf-card" style="margin-bottom:12px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'<div>'
                f'<b>{row["Pipeline"]}</b><br>'
                f'<span class="sf-metric-sub">Triggered by: {row["Trigger"]}</span>'
                f'</div>'
                f'<div style="text-align:right;">'
                f'{status_badge(row["Status"])}<br>'
                f'<span class="sf-metric-sub">{row["When"]}</span>'
                f'</div>'
                f'</div></div>',
                unsafe_allow_html=True
            )
    
    # Right column - Detailed Issues
    with right:
        st.markdown(
            f'<div class="sf-card-title">Active Issues {status_badge("High")}</div>',
            unsafe_allow_html=True
        )
        
        alert_card(
            title="Analysis Failed",
            message="Check SonarQube logs for connectivity issues with database.",
            alert_type="error"
        )
        
        col1, col2 = st.columns(2)
        with col1:
            st.button("🔄 Retry", use_container_width=True)
        with col2:
            st.button("⏭️ Skip", use_container_width=True)

    st.markdown("####")
    
    # Charts Section
    left, right = st.columns(2)
    
    with left:
        st.markdown('<div class="sf-card-title">Pipeline Velocity</div>', unsafe_allow_html=True)
        st.caption("Runs per week")
        
        df = md.pipeline_velocity()
        fig = create_bar_chart(df, "Week", "Runs", PURPLE, 200)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    
    with right:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown('<div class="sf-card-title">Health Index</div>', unsafe_allow_html=True)
        
        st.markdown(
            '<div class="sf-metric-value" style="font-size:1.8rem;">94.2%</div>'
            '<div class="sf-metric-sub">vs 88.1% previous sprint</div>',
            unsafe_allow_html=True
        )
        
        st.progress(0.942)
        st.caption("📍 EU-Central-1")
        st.markdown('</div>', unsafe_allow_html=True)
