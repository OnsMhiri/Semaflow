"""
components/tables.py
--------------------
Reusable table components with clean styling.
"""

import pandas as pd
import streamlit as st


def render_table(df: pd.DataFrame, status_columns: list = None) -> None:
    """
    Render a styled table with optional status badge columns.
    
    Args:
        df: DataFrame to render
        status_columns: List of column names that should be rendered as status badges
    """
    if status_columns is None:
        status_columns = []
    
    df_display = df.copy()
    
    # Apply status badges to specified columns
    for col in status_columns:
        if col in df_display.columns:
            df_display[col] = df_display[col].apply(_status_to_badge)
    
    # Render as HTML table with our styling
    html = df_display.to_html(escape=False, index=False, classes="sf-table")
    st.markdown(
        f'<div class="sf-table-wrapper">{html}</div>',
        unsafe_allow_html=True
    )


def _status_to_badge(status: str) -> str:
    """Convert a status string to a styled badge."""
    status_lower = status.lower()
    
    # Determine badge color based on status
    if status_lower in ("healthy", "ready", "success", "passed", "ok", "synced", "attached", "active", "online", "deployed", "running"):
        kind = "green"
    elif status_lower in ("degraded", "failed", "fault", "notready", "error", "out of sync", "detached"):
        kind = "red"
    elif status_lower in ("warning", "pending", "degraded"):
        kind = "orange"
    else:
        kind = "blue"
    
    return f'<span class="sf-badge sf-badge-{kind}">{status}</span>'


def render_simple_table(headers: list, rows: list) -> None:
    """
    Render a simple table from headers and rows.
    
    Args:
        headers: List of column headers
        rows: List of row data (each row is a list)
    """
    df = pd.DataFrame(rows, columns=headers)
    render_table(df)
