"""
pages/monitoring.py
-------------------
System monitoring dashboard with Prometheus and Grafana metrics.
"""

import streamlit as st
import mock_data as md
from components import page_header, status_badge, console_logs
from components.charts import create_area_chart, create_line_chart
from theme import PURPLE


def render_monitoring():
    """Render the monitoring dashboard page."""
    page_header("System Monitoring")
    
    # Deploy Button
    col1, col2 = st.columns([4, 1])
    with col2:
        if st.button("🚀 Deploy Stack", type="primary", use_container_width=True):
            st.success("✓ Monitoring stack deployment initiated")
    
    st.radio(
        "Time Range",
        ["Last 1h", "Last 6h", "Last 24h", "Last 7d", "Custom"],
        horizontal=True,
        label_visibility="collapsed"
    )

    st.markdown("####")
    
    # CPU and Memory Metrics
    col1, col2 = st.columns([1.4, 1])
    
    with col1:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown('<div class="sf-card-title">CPU USAGE (AGGREGATED)</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="sf-metric-value" style="font-size:1.5rem;">34.2% '
            '<span class="sf-metric-sub">of 64 Cores</span></div>',
            unsafe_allow_html=True
        )
        
        df = md.monitoring_cpu_series()
        fig = create_area_chart(df, "Time", "CPU %", PURPLE, 220)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown('<div class="sf-card-title">MEMORY USAGE</div>', unsafe_allow_html=True)
        
        st.metric("Allocated", "12.8 GiB", delta="72% capacity")
        st.progress(0.72)
        
        st.markdown("####")
        
        st.metric("Buffer / Cache", "2.1 GiB", delta="18% capacity")
        st.progress(0.18)
        
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("####")
    
    # Network and Pod Status
    col1, col2 = st.columns([1.4, 1])
    
    with col1:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown('<div class="sf-card-title">NETWORK I/O</div>', unsafe_allow_html=True)
        
        df = md.monitoring_network_series()
        
        import plotly.express as px
        from components.charts import styled_chart
        
        fig = px.line(
            df,
            x="Time",
            y=["Inbound (MB/s)", "Outbound (MB/s)"],
            color_discrete_sequence=[PURPLE, "#D9CCF5"]
        )
        fig.update_layout(showlegend=True, legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        ))
        st.plotly_chart(styled_chart(fig, 200), use_container_width=True, config={"displayModeBar": False})
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown(
            f'<div class="sf-card-title">POD STATUS {status_badge("All Healthy")}</div>',
            unsafe_allow_html=True
        )
        
        grid = md.pod_status_grid()
        color_map = {"ok": "#12B76A", "warn": "#F79009", "err": "#F04438"}
        
        cells = "".join(
            f'<span style="display:inline-block;width:38px;height:38px;margin:6px;'
            f'border-radius:8px;background:{color_map[p["status"]]};color:white;'
            f'font-size:0.7rem;text-align:center;line-height:38px;font-weight:600;">'
            f'{p["name"]}</span>'
            for p in grid
        )
        
        st.markdown(f'<div style="margin-top:12px;">{cells}</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown("####")
    
    # Prometheus Events
    console_logs(md.prometheus_events(), max_height=200, title="Prometheus Scrape Events")
    
    st.markdown("####")
    
    # Quick Actions
    col1, col2 = st.columns(2)
    with col1:
        st.button("📊 Grafana", use_container_width=True, type="secondary")
    with col2:
        st.button("🔍 Prometheus", use_container_width=True, type="secondary")
