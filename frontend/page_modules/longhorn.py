"""
pages/longhorn.py
-----------------
Longhorn distributed block storage management.
"""

import streamlit as st
import mock_data as md
from components import page_header, metric_card, status_badge, console_logs, render_table


def render_longhorn():
    """Render the Longhorn storage management page."""
    page_header("Longhorn Storage")
    
    # Deploy Button
    col1, col2, col3 = st.columns([3, 1, 1])
    with col2:
        if st.button("🚀 Deploy Longhorn", type="primary", use_container_width=True):
            st.success("✓ Longhorn deployment initiated")
    with col3:
        st.button("➕ Create Volume", type="secondary", use_container_width=True)

    st.markdown("####")
    
    # Top Metrics
    col1, col2, col3 = st.columns(3)
    
    with col1:
        metric_card(
            title="Total Storage Capacity",
            value="1.45 TiB",
            progress=0.65,
            subtitle="942 GiB used · 65%"
        )
    
    with col2:
        metric_card(
            title="Active Volumes",
            value="42",
            subtitle="↑ 4 new this week"
        )
    
    with col3:
        metric_card(
            title="System Health",
            value="",
            badge_text="Healthy",
            badge_kind="green",
            subtitle="All 3 replicas synchronized"
        )

    st.markdown("####")
    
    # Attached Volumes
    st.markdown('<div class="sf-card-title">Attached Volumes</div>', unsafe_allow_html=True)
    st.markdown('<div style="margin-top:12px;"></div>', unsafe_allow_html=True)
    
    df = md.longhorn_volumes()
    render_table(df, status_columns=["Status"])

    st.markdown("####")
    
    # System Events
    console_logs(md.longhorn_events(), max_height=240, title="System Events")
    
    st.markdown("####")
    
    # Actions
    col1, col2 = st.columns(2)
    with col1:
        st.button("📊 Metrics", use_container_width=True)
    with col2:
        st.button("📸 Snapshot", use_container_width=True)
