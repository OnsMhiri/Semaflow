"""
pages/settings.py
-----------------
Platform settings and configuration management.
"""

import streamlit as st
from components import page_header, status_badge


def render_settings():
    """Render the settings page."""
    page_header(
        "Platform Settings",
        "Manage global configurations, integrations, and platform state."
    )

    col1, col2 = st.columns(2)
    
    # Left column - API Configuration
    with col1:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown(
            f'<div class="sf-card-title">⚙️ API Configuration {status_badge("v1.4 Stable")}</div>',
            unsafe_allow_html=True
        )
        
        st.text_input(
            "API Endpoint",
            value="https://api.ops.internship.dev/v1",
            help="Base URL for the API"
        )
        
        st.text_input(
            "Timeout (ms)",
            value="10000",
            help="Request timeout in milliseconds"
        )
        
        st.text_input(
            "Auth Token",
            value="••••••••••••••••••••",
            type="password",
            help="Authentication token for API requests"
        )
        
        st.caption("⚠️ Never share your API keys in public repositories.")
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Right column - User Management
    with col2:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown('<div class="sf-card-title">👤 User Management</div>', unsafe_allow_html=True)
        
        st.markdown(
            '<div style="padding:12px 0;">'
            '<div style="margin-bottom:16px;">'
            '<div style="display:flex;align-items:center;gap:8px;">'
            '<div style="width:32px;height:32px;background:#7C3AED;border-radius:50%;'
            'display:flex;align-items:center;justify-content:center;color:white;font-weight:600;">JD</div>'
            '<div><b>Jane Doe</b><br><span class="sf-metric-sub">ADMIN</span></div>'
            '</div></div>'
            '<div style="margin-bottom:16px;">'
            '<div style="display:flex;align-items:center;gap:8px;">'
            '<div style="width:32px;height:32px;background:#12B76A;border-radius:50%;'
            'display:flex;align-items:center;justify-content:center;color:white;font-weight:600;">AS</div>'
            '<div><b>Alex Smith</b><br><span class="sf-metric-sub">OPERATOR</span></div>'
            '</div></div></div>',
            unsafe_allow_html=True
        )
        
        st.button("➕ Add Team Member", use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("####")
    
    # Notification Preferences and Platform Reset
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown('<div class="sf-card-title">🔔 Notification Preferences</div>', unsafe_allow_html=True)
        
        st.toggle(
            "Slack Alerts",
            value=True,
            help="Real-time incident reporting via Slack"
        )
        st.caption("Real-time incident reporting")
        
        st.markdown("####")
        
        st.toggle(
            "Email Digest",
            value=False,
            help="Daily system health summary via email"
        )
        st.caption("Daily system health summary")
        
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        st.markdown(
            '<div class="sf-card" style="border-color:#FBD5D2;background:#FFF7F6;">'
            '<div class="sf-card-title" style="color:#F04438;">⚠️ Platform Reset</div>'
            '<div style="font-size:0.88rem;color:#8B85A0;margin:12px 0;">'
            'Clears all configuration files, database records, and logs. '
            '<b>This action cannot be undone.</b>'
            '</div>',
            unsafe_allow_html=True
        )
        
        if st.button("🗑️ Reset Platform", type="secondary", use_container_width=True):
            st.warning("⚠️ Platform reset is disabled in demo mode")
        
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("####")
    
    # Action Buttons
    col1, col2, col3 = st.columns([2, 1, 1])
    with col2:
        st.button("↩️ Discard Changes", use_container_width=True)
    with col3:
        st.button("💾 Save All", type="primary", use_container_width=True)
    
    st.markdown("####")
    
    # System Information
    st.markdown('<div class="sf-card">', unsafe_allow_html=True)
    st.markdown('<div class="sf-card-title">📊 System Information</div>', unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Version", "v2.4.1")
        st.metric("Build", "#8472a")
    with col2:
        st.metric("Uptime", "14d 7h")
        st.metric("Last Deploy", "3 days ago")
    with col3:
        st.metric("Environment", "Production")
        st.metric("Region", "EU-Central-1")
    
    st.markdown('</div>', unsafe_allow_html=True)
