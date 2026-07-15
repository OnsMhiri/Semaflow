"""
components/badges.py
--------------------
Badge components for status indicators and labels.
"""

from theme import GREEN, GREEN_BG, RED, RED_BG, ORANGE, ORANGE_BG, BLUE, BLUE_BG, MUTED


def badge(text: str, kind: str = "green") -> str:
    """
    Create a colored badge element.
    
    Args:
        text: The text to display in the badge
        kind: Color scheme - "green", "red", "orange", "blue", or "muted"
    
    Returns:
        HTML string for the badge
    """
    return f'<span class="sf-badge sf-badge-{kind}">{text}</span>'


def status_badge(status: str) -> str:
    """
    Auto-detect badge color based on status text.
    
    Args:
        status: Status text (e.g., "healthy", "failed", "running")
    
    Returns:
        HTML string for the appropriate colored badge
    """
    status_lower = status.lower()
    
    # Green - positive states
    if status_lower in ("healthy", "success", "passed", "attached", "ready", 
                        "ok", "synced", "stable", "deployed", "active"):
        return badge(status, "green")
    
    # Red - negative states
    if status_lower in ("degraded", "failed", "fault", "notready", 
                        "out of sync", "error", "critical"):
        return badge(status, "red")
    
    # Orange - warning states
    if status_lower in ("warning", "warn", "pending", "degraded"):
        return badge(status, "orange")
    
    # Blue - informational states
    if status_lower in ("running", "detached", "scan", "scanning", "processing"):
        return badge(status, "blue")
    
    # Default - muted
    return badge(status, "muted")
