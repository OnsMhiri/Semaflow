"""
utils/validators.py
-------------------
Input validation utilities.
"""

import re
from typing import Tuple


def validate_ip(ip_address: str) -> Tuple[bool, str]:
    """
    Validate an IP address (IPv4 or IPv6).
    
    Args:
        ip_address: IP address string
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    # IPv4 pattern
    ipv4_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
    
    if re.match(ipv4_pattern, ip_address):
        # Validate each octet
        octets = ip_address.split('.')
        for octet in octets:
            if int(octet) > 255:
                return False, f"Invalid IPv4 address: octet {octet} exceeds 255"
        return True, ""
    
    # Basic IPv6 pattern (simplified)
    ipv6_pattern = r'^([0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}$'
    if re.match(ipv6_pattern, ip_address):
        return True, ""
    
    # Check for compressed IPv6 (with ::)
    if '::' in ip_address:
        parts = ip_address.split('::')
        if len(parts) == 2:
            return True, ""
    
    return False, "Invalid IP address format"


def validate_port(port: int) -> Tuple[bool, str]:
    """
    Validate a port number.
    
    Args:
        port: Port number
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not isinstance(port, int):
        return False, "Port must be an integer"
    
    if port < 1 or port > 65535:
        return False, "Port must be between 1 and 65535"
    
    return True, ""


def validate_url(url: str) -> Tuple[bool, str]:
    """
    Validate a URL.
    
    Args:
        url: URL string
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    url_pattern = r'^https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)$'
    
    if re.match(url_pattern, url):
        return True, ""
    
    return False, "Invalid URL format"


def validate_hostname(hostname: str) -> Tuple[bool, str]:
    """
    Validate a hostname.
    
    Args:
        hostname: Hostname string
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    # Hostname pattern: alphanumeric, hyphens, dots
    hostname_pattern = r'^([a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)*[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?$'
    
    if len(hostname) > 253:
        return False, "Hostname too long (max 253 characters)"
    
    if re.match(hostname_pattern, hostname):
        return True, ""
    
    return False, "Invalid hostname format"


def validate_email(email: str) -> Tuple[bool, str]:
    """
    Validate an email address.
    
    Args:
        email: Email address string
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    if re.match(email_pattern, email):
        return True, ""
    
    return False, "Invalid email format"
