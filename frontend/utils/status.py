"""
utils/status.py
---------------
Status mapping and color utilities.
"""

from typing import Tuple


def get_status_color(status: str) -> Tuple[str, str]:
    """
    Get color scheme for a status value.
    
    Args:
        status: Status string
    
    Returns:
        Tuple of (background_color, text_color)
    """
    status_lower = status.lower()
    
    # Green - positive states
    if status_lower in ("healthy", "success", "passed", "attached", "ready", 
                        "ok", "synced", "stable", "deployed", "active"):
        return ("#E7F9F0", "#12B76A")
    
    # Red - negative states
    if status_lower in ("degraded", "failed", "fault", "notready", 
                        "out of sync", "error", "critical", "down"):
        return ("#FDECEC", "#F04438")
    
    # Orange - warning states
    if status_lower in ("warning", "warn", "pending", "degraded", "detached"):
        return ("#FEF3E4", "#F79009")
    
    # Blue - informational states
    if status_lower in ("running", "scan", "scanning", "processing", "building"):
        return ("#EAF0FE", "#5B8DEF")
    
    # Default - muted
    return ("#F1EEF9", "#8B85A0")


def map_status_text(status: str) -> str:
    """
    Normalize status text to standard format.
    
    Args:
        status: Input status string
    
    Returns:
        Normalized status string
    """
    status_map = {
        "ok": "OK",
        "healthy": "Healthy",
        "success": "Success",
        "passed": "Passed",
        "failed": "Failed",
        "error": "Error",
        "warning": "Warning",
        "warn": "Warning",
        "running": "Running",
        "pending": "Pending",
        "ready": "Ready",
        "notready": "Not Ready",
        "synced": "Synced",
        "out of sync": "Out of Sync",
        "degraded": "Degraded",
        "critical": "Critical",
        "stable": "Stable",
        "deployed": "Deployed",
        "active": "Active",
    }
    
    return status_map.get(status.lower(), status)


def get_health_score(metrics: dict) -> Tuple[float, str]:
    """
    Calculate overall health score from various metrics.
    
    Args:
        metrics: Dictionary of metric values
    
    Returns:
        Tuple of (score 0-100, status text)
    """
    # Simple weighted average implementation
    # Can be customized based on specific needs
    total_weight = 0
    weighted_sum = 0
    
    # Example weights for common metrics
    weights = {
        'uptime': 0.3,
        'cpu_usage': 0.2,
        'memory_usage': 0.2,
        'error_rate': 0.15,
        'response_time': 0.15,
    }
    
    for metric, weight in weights.items():
        if metric in metrics:
            value = metrics[metric]
            # Normalize to 0-100 scale (may need adjustment per metric)
            if metric == 'uptime':
                normalized = value
            elif metric in ('cpu_usage', 'memory_usage'):
                # Lower is better for usage metrics
                normalized = max(0, 100 - value)
            elif metric == 'error_rate':
                # Lower is better
                normalized = max(0, 100 - value * 10)
            else:
                normalized = value
            
            weighted_sum += normalized * weight
            total_weight += weight
    
    if total_weight == 0:
        return 100.0, "Unknown"
    
    score = weighted_sum / total_weight
    
    # Determine status based on score
    if score >= 90:
        status = "Excellent"
    elif score >= 75:
        status = "Good"
    elif score >= 60:
        status = "Fair"
    elif score >= 40:
        status = "Poor"
    else:
        status = "Critical"
    
    return round(score, 1), status
