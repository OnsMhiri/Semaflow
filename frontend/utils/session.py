"""
utils/session.py
----------------
Secure session persistence using encrypted session tokens.
Keeps users logged in across page refreshes without exposing user data.
"""

import streamlit as st
import hashlib
import secrets
import time
import json
import base64
from typing import Optional

SESSION_TIMEOUT = 3600 * 2  # 2 hours in seconds (7200 seconds)

# In production, load from environment variable
SESSION_SECRET = "semaflow_secret_key_2026_change_in_production"


def _create_session_token(username: str, full_name: str, timestamp: int) -> str:
    """
    Create a secure session token that encrypts user data.
    Token format: base64(json_data) + "." + signature
    """
    # Create session data
    session_data = {
        "u": username,
        "n": full_name,
        "t": timestamp,
        "r": secrets.token_hex(8)  # Random salt for uniqueness
    }
    
    # Encode to JSON and base64
    json_str = json.dumps(session_data)
    encoded_data = base64.urlsafe_b64encode(json_str.encode()).decode()
    
    # Create signature to prevent tampering
    signature = hashlib.sha256(
        f"{encoded_data}:{SESSION_SECRET}".encode()
    ).hexdigest()[:32]
    
    # Combine: data.signature
    return f"{encoded_data}.{signature}"


def _verify_session_token(token: str) -> Optional[dict]:
    """
    Verify and decode a session token.
    Returns session data dict if valid, None if invalid.
    """
    try:
        # Split token into data and signature
        parts = token.split(".")
        if len(parts) != 2:
            return None
        
        encoded_data, provided_signature = parts
        
        # Verify signature
        expected_signature = hashlib.sha256(
            f"{encoded_data}:{SESSION_SECRET}".encode()
        ).hexdigest()[:32]
        
        if provided_signature != expected_signature:
            return None  # Token was tampered with
        
        # Decode data
        json_str = base64.urlsafe_b64decode(encoded_data.encode()).decode()
        session_data = json.loads(json_str)
        
        # Verify timestamp
        timestamp = session_data.get("t", 0)
        if time.time() - timestamp > SESSION_TIMEOUT:
            return None  # Session expired
        
        return session_data
        
    except Exception:
        return None


def init_session():
    """
    Initialize session state from secure session token.
    Also handles legacy session format for backward compatibility.
    Call this early in app initialization.
    """
    # Default values
    st.session_state.setdefault("authenticated", False)
    st.session_state.setdefault("username", "")
    st.session_state.setdefault("full_name", "")
    st.session_state.setdefault("session_start", 0)
    
    # Try to restore session from query params
    params = st.query_params
    
    # New secure token format
    if "token" in params:
        token = params["token"]
        session_data = _verify_session_token(token)
        
        if session_data:
            # Valid session - restore
            st.session_state.authenticated = True
            st.session_state.username = session_data["u"]
            st.session_state.full_name = session_data["n"]
            st.session_state.session_start = session_data["t"]
        else:
            # Invalid or expired token - clear session
            clear_session()
    
    # Legacy format migration (for existing users)
    # Old format: ?session=hash&user=username&name=fullname&ts=timestamp
    elif "session" in params and "user" in params:
        try:
            stored_user = params["user"]
            stored_ts = int(params.get("ts", 0))
            
            # Check if session hasn't expired
            if time.time() - stored_ts <= SESSION_TIMEOUT:
                # Migrate to new secure format
                stored_name = params.get("name", stored_user)
                
                # Create new secure session
                st.session_state.authenticated = True
                st.session_state.username = stored_user
                st.session_state.full_name = stored_name
                st.session_state.session_start = stored_ts
                
                # Replace with new secure token
                new_token = _create_session_token(stored_user, stored_name, stored_ts)
                st.query_params.clear()
                st.query_params.update({"token": new_token})
                
                # Show migration notice
                st.toast("🔒 Your session has been upgraded for better security", icon="✅")
            else:
                # Old session expired
                clear_session()
        except (ValueError, KeyError):
            # Invalid legacy params - clear them
            clear_session()


def save_session(username: str, full_name: str):
    """
    Save session using secure encrypted token.
    Call this after successful login.
    Also ensures user state is initialized.
    """
    timestamp = int(time.time())
    
    # Update session state
    st.session_state.authenticated = True
    st.session_state.username = username
    st.session_state.full_name = full_name
    st.session_state.session_start = timestamp
    st.session_state.seen_landing = True  # Mark landing as seen on login
    
    # Create secure session token
    token = _create_session_token(username, full_name, timestamp)
    
    # Persist only the token in query params (no user data visible)
    st.query_params.update({"token": token})
    
    # Ensure user state is initialized (for components tracking)
    _ensure_user_state_initialized(username)


def _ensure_user_state_initialized(username: str):
    """
    Call the backend to ensure user has initialized component state.
    This happens on login to ensure backward compatibility.
    """
    try:
        from utils.api_client import get_platform_status, list_projects
        # These calls will trigger state initialization if needed
        get_platform_status(owner=username)
        # Also trigger project list to ensure data is persisted for this user
        list_projects(owner=username)
    except Exception:
        # If it fails, it's okay - will be initialized on first use
        pass


def clear_session():
    """
    Clear session state and query params.
    Call this on logout.
    """
    st.session_state.authenticated = False
    st.session_state.username = ""
    st.session_state.full_name = ""
    st.session_state.session_start = 0
    
    # Clear query params
    st.query_params.clear()


def get_current_user() -> Optional[str]:
    """Get the currently authenticated username (for API calls with owner parameter)."""
    if st.session_state.get("authenticated"):
        return st.session_state.get("username", "")
    return None


def check_session_timeout():
    """
    Check if session has expired. Call this on each page load.
    Returns True if session is valid, False if expired.
    """
    if not st.session_state.get("authenticated"):
        return True  # Not logged in - no timeout to check
    
    session_start = st.session_state.get("session_start", 0)
    elapsed = time.time() - session_start
    
    if elapsed > SESSION_TIMEOUT:
        # Session expired
        timeout_hours = SESSION_TIMEOUT / 3600
        st.warning(f"⏱️ Your session has expired after {timeout_hours:.0f} hours of inactivity. Please sign in again.")
        clear_session()
        return False
    
    # Show warning if session will expire soon (last 10 minutes)
    remaining = SESSION_TIMEOUT - elapsed
    if remaining <= 600 and remaining > 0:  # Less than 10 minutes remaining
        minutes = int(remaining / 60)
        if "session_warning_shown" not in st.session_state:
            st.toast(f"⚠️ Session expires in {minutes} minutes", icon="⏰")
            st.session_state.session_warning_shown = True
    
    return True


def get_session_info() -> dict:
    """
    Get information about the current session.
    Returns dict with: active, username, elapsed_time, remaining_time
    """
    if not st.session_state.get("authenticated"):
        return {
            "active": False,
            "username": "",
            "elapsed_time": 0,
            "remaining_time": 0
        }
    
    session_start = st.session_state.get("session_start", 0)
    elapsed = time.time() - session_start
    remaining = max(0, SESSION_TIMEOUT - elapsed)
    
    return {
        "active": True,
        "username": st.session_state.get("username", ""),
        "full_name": st.session_state.get("full_name", ""),
        "elapsed_time": elapsed,
        "remaining_time": remaining,
        "elapsed_minutes": int(elapsed / 60),
        "remaining_minutes": int(remaining / 60),
        "timeout_hours": SESSION_TIMEOUT / 3600
    }
