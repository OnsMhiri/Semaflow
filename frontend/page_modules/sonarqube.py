"""
pages/sonarqube.py
------------------
SonarQube code analysis and quality metrics.
"""

import streamlit as st
import mock_data as md
from components import page_header, metric_card, status_badge
from components.charts import create_line_chart, create_bar_chart
from theme import PURPLE


def render_sonarqube():
    """Render the SonarQube analysis page."""
    page_header("Code Analysis")
    
    # Deploy Button
    col1, col2 = st.columns([4, 1])
    with col2:
        if st.button("🚀 Deploy SonarQube", type="primary", use_container_width=True):
            st.success("✓ SonarQube deployment initiated")
    
    st.caption("PROJECT: main-api-service · Last scan 14 mins ago")

    # Top Metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        metric_card(
            title="Bugs",
            value="12",
            subtitle="+3 since last scan",
            badge_text="HIGH",
            badge_kind="red"
        )
    
    with col2:
        metric_card(
            title="Vulnerabilities",
            value="0",
            subtitle="Stable",
            badge_text="SECURE",
            badge_kind="green"
        )
    
    with col3:
        metric_card(
            title="Code Smells",
            value="148",
            subtitle="-12 improved",
            badge_text="MEDIUM",
            badge_kind="orange"
        )
    
    with col4:
        metric_card(
            title="Coverage",
            value="84.2%",
            subtitle="Pass threshold",
            badge_text="GOOD",
            badge_kind="green"
        )

    col1, col2 = st.columns(2)
    with col1:
        st.button("🔄 Scan Now", type="secondary", use_container_width=True)
    with col2:
        st.button("📊 Full Report", use_container_width=True)

    st.markdown("####")
    
    # Charts Section
    left, right = st.columns([1.5, 1])
    
    with left:
        st.markdown('<div class="sf-card-title">Technical Debt Trend</div>', unsafe_allow_html=True)
        st.caption("Debt reducing over time")
        df = md.sonar_debt_trend()
        fig = create_line_chart(df, "Day", "Debt (hrs)", PURPLE, 240)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    
    with right:
        st.markdown('<div class="sf-card-title">Language Distribution</div>', unsafe_allow_html=True)
        df = md.sonar_language_distribution()
        fig = create_bar_chart(df, "Share", "Language", PURPLE, 150)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        
        st.markdown("####")
        st.markdown('<div class="sf-card-title">Health Snapshot</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div style="margin-top:12px;">'
            f'🟢 <b>A</b> Reliability Rating<br>'
            f'🟠 <b>B</b> Security Rating<br>'
            f'🟣 <b>A</b> Maintainability Rating'
            f'</div>',
            unsafe_allow_html=True
        )

    st.markdown("####")
    
    # Recent Issues
    st.markdown('<div class="sf-card-title">Recent Issues</div>', unsafe_allow_html=True)
    
    for _, row in md.sonarqube_issues().iterrows():
        kind = "red" if row["Severity"] == "BUG" else "orange"
        
        col1, col2 = st.columns([5, 1])
        with col1:
            st.markdown(
                f'<div class="sf-card" style="margin-bottom:12px;">'
                f'<span class="sf-badge sf-badge-{kind}">{row["Severity"]}</span> '
                f'<b style="margin-left:8px;">{row["Title"]}</b><br>'
                f'<span class="sf-metric-sub" style="margin-top:4px;display:block;">{row["Meta"]}</span>'
                f'</div>',
                unsafe_allow_html=True
            )
        with col2:
            st.button("Assign", key=f'assign_{row["Title"][:12]}', use_container_width=True)
