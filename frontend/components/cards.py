"""
components/cards.py
-------------------
Card components for displaying metrics and information.
"""

import streamlit as st
from typing import Optional


def _card_wrapper(content: str, accent: bool = False) -> str:
    """Internal: Wrap content in a card container."""
    cls = "sf-card sf-card-accent" if accent else "sf-card"
    return f'<div class="{cls}">{content}</div>'


def metric_card(
    title: str,
    value: str,
    subtitle: Optional[str] = None,
    badge_text: Optional[str] = None,
    badge_kind: str = "green",
    progress: Optional[float] = None,
    accent: bool = False
) -> None:
    """
    Display a metric card with title, value, and optional subtitle.
    
    Args:
        title: Card title
        value: Main metric value to display
        subtitle: Optional subtitle text
        badge_text: Optional badge text to show next to title
        badge_kind: Badge color scheme
        progress: Optional progress bar value (0.0 to 1.0)
        accent: Whether to show accent border
    """
    badge_html = f' <span class="sf-badge sf-badge-{badge_kind}">{badge_text}</span>' if badge_text else ''
    subtitle_html = f'<div class="sf-metric-sub">{subtitle}</div>' if subtitle else ''
    
    content = (
        f'<div class="sf-card-title">{title}{badge_html}</div>'
        f'<div class="sf-metric-value">{value}</div>'
        f'{subtitle_html}'
    )
    
    st.markdown(_card_wrapper(content, accent), unsafe_allow_html=True)
    
    if progress is not None:
        st.progress(progress)


def info_card(
    title: str,
    items: list[tuple[str, str]],
    badge_text: Optional[str] = None,
    badge_kind: str = "muted",
    accent: bool = False
) -> None:
    """
    Display an information card with key-value pairs.
    
    Args:
        title: Card title
        items: List of (label, value) tuples
        badge_text: Optional badge text
        badge_kind: Badge color scheme
        accent: Whether to show accent border
    """
    badge_html = f' <span class="sf-badge sf-badge-{badge_kind}">{badge_text}</span>' if badge_text else ''
    
    items_html = ''.join([
        f'<div class="sf-info-item">'
        f'<div class="sf-metric-sub">{label}</div>'
        f'<div style="font-weight:600;color:#221C33;">{value}</div>'
        f'</div>'
        for label, value in items
    ])
    
    content = (
        f'<div class="sf-card-title">{title}{badge_html}</div>'
        f'{items_html}'
    )
    
    st.markdown(_card_wrapper(content, accent), unsafe_allow_html=True)


def alert_card(
    title: str,
    message: str,
    alert_type: str = "warning"
) -> None:
    """
    Display an alert card for warnings or errors.
    
    Args:
        title: Alert title
        message: Alert message
        alert_type: "warning" or "error"
    """
    colors = {
        "warning": {"border": "#F79009", "bg": "#FEF3E4", "title": "#DC6803"},
        "error": {"border": "#F04438", "bg": "#FFF7F6", "title": "#F04438"}
    }
    
    color = colors.get(alert_type, colors["warning"])
    
    content = (
        f'<div class="sf-card" style="border-color:{color["border"]};background:{color["bg"]};">'
        f'<div class="sf-card-title" style="color:{color["title"]};">⚠️ {title}</div>'
        f'<div style="font-size:0.82rem;color:#8B85A0;margin-top:8px;">{message}</div>'
        f'</div>'
    )
    
    st.markdown(content, unsafe_allow_html=True)


def data_grid_card(title: str, dataframe) -> None:
    """
    Display a card with a data table.
    
    Args:
        title: Card title
        dataframe: Pandas DataFrame to display
    """
    st.markdown(f'<div class="sf-card-title">{title}</div>', unsafe_allow_html=True)
    st.dataframe(dataframe, use_container_width=True, hide_index=True)


def credentials_card(creds: dict) -> None:
    """
    Display a credentials card with UI link and access tokens.
    """
    if "error" in creds:
        alert_card("Credentials Unavailable", creds["error"])
        return

    st.markdown("<br>", unsafe_allow_html=True)
    st.link_button(f"🌐 Open UI: {creds.get('url')}", creds.get("url"), type="primary", use_container_width=True)
    
    items = [
        ("Username", creds.get("username", "")),
        ("Password", creds.get("password", ""))
    ]
    if "token" in creds:
        items.append((creds.get("token_name", "Token"), creds.get("token", "")))
        
    info_card("🔑 Access Credentials", items, accent=True)
