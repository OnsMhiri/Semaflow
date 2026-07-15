"""
utils/formatters.py
-------------------
Data formatting utilities.
"""

from datetime import datetime
from typing import Union


def format_bytes(bytes_value: Union[int, float], precision: int = 2) -> str:
    """
    Format bytes to human-readable format (KB, MB, GB, TB).
    
    Args:
        bytes_value: Number of bytes
        precision: Decimal precision
    
    Returns:
        Formatted string (e.g., "4.2 GB")
    """
    units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
    value = float(bytes_value)
    unit_index = 0
    
    while value >= 1024 and unit_index < len(units) - 1:
        value /= 1024
        unit_index += 1
    
    if unit_index == 0:
        return f"{int(value)} {units[unit_index]}"
    
    return f"{value:.{precision}f} {units[unit_index]}"


def format_percentage(value: Union[int, float], precision: int = 1) -> str:
    """
    Format a number as a percentage.
    
    Args:
        value: Numeric value (0-100 or 0-1, auto-detected)
        precision: Decimal precision
    
    Returns:
        Formatted percentage string (e.g., "78.5%")
    """
    # If value is between 0 and 1, assume it's a decimal
    if 0 <= value <= 1:
        value *= 100
    
    return f"{value:.{precision}f}%"


def format_duration(seconds: Union[int, float]) -> str:
    """
    Format duration in seconds to human-readable format.
    
    Args:
        seconds: Duration in seconds
    
    Returns:
        Formatted string (e.g., "2h 15m", "45s")
    """
    if seconds < 60:
        return f"{int(seconds)}s"
    
    minutes = int(seconds // 60)
    if minutes < 60:
        remaining_seconds = int(seconds % 60)
        if remaining_seconds > 0:
            return f"{minutes}m {remaining_seconds}s"
        return f"{minutes}m"
    
    hours = minutes // 60
    remaining_minutes = minutes % 60
    if hours < 24:
        if remaining_minutes > 0:
            return f"{hours}h {remaining_minutes}m"
        return f"{hours}h"
    
    days = hours // 24
    remaining_hours = hours % 24
    if remaining_hours > 0:
        return f"{days}d {remaining_hours}h"
    return f"{days}d"


def format_timestamp(timestamp: Union[str, datetime], format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    Format a timestamp to a readable string.
    
    Args:
        timestamp: Timestamp as string or datetime object
        format_str: Output format string
    
    Returns:
        Formatted timestamp string
    """
    if isinstance(timestamp, str):
        return timestamp
    
    if isinstance(timestamp, datetime):
        return timestamp.strftime(format_str)
    
    return str(timestamp)


def format_number(value: Union[int, float], precision: int = 0) -> str:
    """
    Format large numbers with thousands separators.
    
    Args:
        value: Numeric value
        precision: Decimal precision
    
    Returns:
        Formatted number string (e.g., "1,234,567")
    """
    if precision == 0:
        return f"{int(value):,}"
    return f"{value:,.{precision}f}"


def truncate_text(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """
    Truncate text to a maximum length.
    
    Args:
        text: Input text
        max_length: Maximum length
        suffix: Suffix to add if truncated
    
    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text
    
    return text[:max_length - len(suffix)] + suffix
