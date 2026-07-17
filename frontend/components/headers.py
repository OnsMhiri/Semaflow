"""
components/headers.py
---------------------
Header components for pages and sections.
"""

import streamlit as st


def page_header(title: str, subtitle: str = "", icon: str = "", action_button: dict = None) -> None:
    """
    Display a professional page header with title, icon, subtitle, and optional action button.
    
    Args:
        title: Main page title
        subtitle: Optional subtitle or description
        icon: Optional emoji icon
        action_button: Optional dict with 'text' and 'key' for action button
    """
    icon_html = f'<span style="font-size:2rem;margin-right:12px;">{icon}</span>' if icon else ''
    
    if action_button:
        col1, col2 = st.columns([4, 1])
        with col1:
            st.markdown(
                f'''
                <div style="display:flex;align-items:center;margin-bottom:0.5rem;">
                    {icon_html}
                    <div class="sf-page-title" style="margin:0;">{title}</div>
                </div>
                ''', 
                unsafe_allow_html=True
            )
            if subtitle:
                st.markdown(f'<div class="sf-page-sub" style="margin-top:4px;">{subtitle}</div>', unsafe_allow_html=True)
        with col2:
            st.button(
                action_button.get('text', 'Action'),
                key=action_button.get('key', 'action_btn'),
                type="primary",
                use_container_width=True
            )
    else:
        st.markdown(
            f'''
            <div style="display:flex;align-items:center;margin-bottom:0.5rem;">
                {icon_html}
                <div class="sf-page-title" style="margin:0;">{title}</div>
            </div>
            ''', 
            unsafe_allow_html=True
        )
        if subtitle:
            st.markdown(f'<div class="sf-page-sub" style="margin-top:4px;margin-bottom:1.5rem;">{subtitle}</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div style="margin-bottom:1.5rem;"></div>', unsafe_allow_html=True)


def section_header(title: str, badge_text: str = None, badge_kind: str = "muted") -> None:
    """
    Display a section header within a page.
    
    Args:
        title: Section title
        badge_text: Optional badge text
        badge_kind: Badge color scheme
    """
    badge_html = f' <span class="sf-badge sf-badge-{badge_kind}">{badge_text}</span>' if badge_text else ''
    st.markdown(f'<div class="sf-card-title" style="margin-top:1.5rem;margin-bottom:0.8rem;">{title}{badge_html}</div>', unsafe_allow_html=True)


def divider() -> None:
    """Add a visual divider between sections."""
    st.markdown('<div style="margin:1.5rem 0;"></div>', unsafe_allow_html=True)


def small_spacer() -> None:
    """Add a small vertical space."""
    st.markdown('<div style="margin:0.75rem 0;"></div>', unsafe_allow_html=True)


def large_spacer() -> None:
    """Add a large vertical space."""
    st.markdown('<div style="margin:2rem 0;"></div>', unsafe_allow_html=True)
