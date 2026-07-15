"""
components/charts.py
--------------------
Chart styling utilities for consistent Plotly charts.
"""

import plotly.graph_objects as go
from theme import PURPLE


def styled_chart(fig: go.Figure, height: int = 260) -> go.Figure:
    """
    Apply consistent styling to a Plotly figure with DARK, VISIBLE text.
    
    Args:
        fig: Plotly figure object
        height: Chart height in pixels
    
    Returns:
        Styled Plotly figure
    """
    fig.update_layout(
        height=height,
        margin=dict(l=50, r=30, t=40, b=50),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="sans-serif",
            color="#221C33",  # DARK text
            size=12
        ),
        showlegend=False,
        hovermode='x unified',
    )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        showline=True,
        linewidth=1,
        linecolor='#EDE8F8',
        tickfont=dict(
            size=11,
            color='#221C33'  # DARK text for axis labels
        ),
        automargin=True,
        title_font=dict(
            size=12,
            color='#221C33'  # DARK text for axis title
        )
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#F6F3FC",
        zeroline=False,
        showline=False,
        tickfont=dict(
            size=11,
            color='#221C33'  # DARK text for axis labels
        ),
        automargin=True,
        title_font=dict(
            size=12,
            color='#221C33'  # DARK text for axis title
        )
    )
    
    # Update trace text colors to be DARK
    fig.update_traces(
        textfont=dict(color='#221C33'),
        hoverlabel=dict(
            bgcolor="white",
            font_size=12,
            font_family="sans-serif",
            font_color='#221C33'
        )
    )
    
    return fig


def create_bar_chart(df, x_col: str, y_col: str, color: str = PURPLE, height: int = 260):
    """
    Create a styled bar chart with DARK, VISIBLE text.
    
    Args:
        df: DataFrame with data
        x_col: Column name for x-axis
        y_col: Column name for y-axis
        color: Bar color
        height: Chart height
    
    Returns:
        Styled Plotly figure
    """
    import plotly.express as px
    fig = px.bar(df, x=x_col, y=y_col, color_discrete_sequence=[color])
    fig.update_traces(
        textfont=dict(color='#221C33'),
        marker=dict(line=dict(color='rgba(0,0,0,0.1)', width=1))
    )
    return styled_chart(fig, height)


def create_line_chart(df, x_col: str, y_col: str, color: str = PURPLE, height: int = 260):
    """
    Create a styled line chart with DARK, VISIBLE text.
    
    Args:
        df: DataFrame with data
        x_col: Column name for x-axis
        y_col: Column name for y-axis
        color: Line color
        height: Chart height
    
    Returns:
        Styled Plotly figure
    """
    import plotly.express as px
    fig = px.line(df, x=x_col, y=y_col, color_discrete_sequence=[color])
    fig.update_traces(
        line_shape="spline",
        line=dict(width=3),
        textfont=dict(color='#221C33')
    )
    return styled_chart(fig, height)


def create_area_chart(df, x_col: str, y_col: str, color: str = PURPLE, height: int = 260):
    """
    Create a styled area chart with DARK, VISIBLE text.
    
    Args:
        df: DataFrame with data
        x_col: Column name for x-axis
        y_col: Column name for y-axis
        color: Area color
        height: Chart height
    
    Returns:
        Styled Plotly figure
    """
    import plotly.express as px
    fig = px.area(df, x=x_col, y=y_col, color_discrete_sequence=[color])
    fig.update_traces(
        textfont=dict(color='#221C33'),
        fillcolor=color,
        line=dict(color=color, width=2)
    )
    return styled_chart(fig, height)
