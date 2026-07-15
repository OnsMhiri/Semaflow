"""
components/console.py
---------------------
Terminal/console log display components.
"""

import streamlit as st
from typing import List, Tuple


def _log_line(ts: str, level: str, msg: str) -> str:
    """Format a single log line with timestamp and level."""
    cls_map = {
        "OK": "sf-log-ok",
        "WARN": "sf-log-warn",
        "ERR": "sf-log-err",
        "ERROR": "sf-log-err",
        "INFO": "sf-log-info"
    }
    cls = cls_map.get(level, "sf-log-info")
    return f'<span class="sf-log-ts">[{ts}]</span> <span class="{cls}">{level}</span> {msg}<br>'


def console_logs(
    logs: List[Tuple[str, str, str]],
    max_height: int = 260,
    title: str = None
) -> None:
    """
    Display a console-style log viewer.
    
    Args:
        logs: List of (timestamp, level, message) tuples
        max_height: Maximum height in pixels
        title: Optional title above the console
    """
    if title:
        st.markdown(f'<div class="sf-card-title">{title}</div>', unsafe_allow_html=True)
    
    html = "".join(_log_line(ts, lvl, msg) for ts, lvl, msg in logs)
    st.markdown(
        f'<div class="sf-console" style="max-height:{max_height}px;">{html}</div>',
        unsafe_allow_html=True
    )


def code_block(title: str, code: str, language: str = "bash") -> None:
    """
    Display a code block with title.
    
    Args:
        title: Block title
        code: Code content
        language: Syntax highlighting language
    """
    st.markdown(f'<div class="sf-card-title">{title}</div>', unsafe_allow_html=True)
    st.code(code, language=language)
