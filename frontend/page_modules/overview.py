"""
pages/overview.py
-----------------
Overview dashboard page showing system-wide status and metrics.
"""

import streamlit as st
import plotly.graph_objects as go

import mock_data as md
from components import page_header, metric_card, console_logs, status_badge, small_spacer, large_spacer
from components.charts import styled_chart
from theme import PURPLE, GREEN


def render_overview():
    """Render the overview dashboard page."""
    page_header("Overview")
    
    small_spacer()

    # Top metrics row
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        metric_card(
            title="Nodes",
            value="5",
            subtitle="Active nodes",
            badge_text="HEALTHY",
            badge_kind="green"
        )
    
    with col2:
        metric_card(
            title="Deployments",
            value="Synced",
            subtitle="ArgoCD status",
            badge_text="OK",
            badge_kind="green"
        )
    
    with col3:
        metric_card(
            title="Alerts",
            value="2",
            subtitle="Active alerts",
            badge_text="WARNING",
            badge_kind="red"
        )
    
    with col4:
        metric_card(
            title="Storage",
            value="78%",
            progress=0.78
        )

    large_spacer()
    
    # Platform Components Section
    st.markdown("**Platform Components**", unsafe_allow_html=True)
    
    small_spacer()
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(
            '<div class="sf-card">'
            f'<div class="sf-card-title">GitLab {status_badge("Deployed")}</div>'
            '<div style="display:flex;justify-content:space-between;margin-top:12px;">'
            '<div><div class="sf-metric-sub">Version</div><b>16.3.4-ee</b></div>'
            '<div><div class="sf-metric-sub">Uptime</div><b>99.98%</b></div>'
            '</div></div>',
            unsafe_allow_html=True
        )
    
    with col2:
        st.markdown(
            '<div class="sf-card">'
            f'<div class="sf-card-title">ArgoCD {status_badge("Running")}</div>'
            '<div style="display:flex;justify-content:space-between;margin-top:12px;">'
            '<div><div class="sf-metric-sub">Applications</div><b>24 apps</b></div>'
            '<div><div class="sf-metric-sub">Sync Policy</div><b>Automated</b></div>'
            '</div></div>',
            unsafe_allow_html=True
        )
    
    with col3:
        st.markdown(
            '<div class="sf-card sf-card-accent">'
            f'<div class="sf-card-title">Longhorn {status_badge("Warning")}</div>'
            '<div style="margin-top:12px;"><div class="sf-metric-sub">Alert</div>'
            '<b style="color:#F04438;">Disk pressure</b></div>'
            '<div style="margin-top:8px;"><div class="sf-metric-sub">Node</div><b>worker-03</b></div>'
            '</div>',
            unsafe_allow_html=True
        )
    
    small_spacer()
    
    # Second row of platform components
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(
            '<div class="sf-card">'
            f'<div class="sf-card-title">SonarQube {status_badge("Active")}</div>'
            '<div style="display:flex;justify-content:space-between;margin-top:12px;">'
            '<div><div class="sf-metric-sub">Projects</div><b>12</b></div>'
            '<div><div class="sf-metric-sub">Quality Gate</div><b>Passed</b></div>'
            '</div></div>',
            unsafe_allow_html=True
        )
    
    with col2:
        st.markdown(
            '<div class="sf-card">'
            f'<div class="sf-card-title">Prometheus + Grafana {status_badge("Healthy")}</div>'
            '<div style="display:flex;justify-content:space-between;margin-top:12px;">'
            '<div><div class="sf-metric-sub">Targets</div><b>48 up</b></div>'
            '<div><div class="sf-metric-sub">Dashboards</div><b>15</b></div>'
            '</div></div>',
            unsafe_allow_html=True
        )
    
    with col3:
        st.markdown(
            '<div class="sf-card">'
            f'<div class="sf-card-title">Cluster Status {status_badge("Online")}</div>'
            '<div style="display:flex;justify-content:space-between;margin-top:12px;">'
            '<div><div class="sf-metric-sub">Nodes</div><b>5 ready</b></div>'
            '<div><div class="sf-metric-sub">Pods</div><b>124 running</b></div>'
            '</div></div>',
            unsafe_allow_html=True
        )

    large_spacer()
    
    # Deployment Activity and Logs
    left, right = st.columns([1.5, 1])
    
    with left:
        st.markdown('<div class="sf-card-title">Deployment Activity</div>', unsafe_allow_html=True)
        small_spacer()
        df = md.deployment_activity()
        fig = go.Figure()
        fig.add_bar(x=df["Day"], y=df["Production"], name="Production", marker_color=PURPLE)
        fig.add_bar(x=df["Day"], y=df["Staging"], name="Staging", marker_color="#D9CCF5")
        fig.update_layout(
            barmode="group",
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )
        st.plotly_chart(styled_chart(fig, 280), use_container_width=True, config={"displayModeBar": False})
    
    with right:
        console_logs(md.recent_logs(), max_height=280, title="System Logs")
