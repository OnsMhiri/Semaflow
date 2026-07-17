"""
utils/session.py
----------------
Session persistence using Streamlit's query params and browser storage simulation.
Keeps users logged in across page refreshes.
"""

import streamlit as st
import hashlib
import time
from typing import Optional

SESSION_TIMEOUT = 3600 * 8  # 8 hours in seconds


def _hash_session(username: str, timestamp: int) -> str:
    """Create a simple session hash (NOT cryptographically secure, for demo only)."""
    secret = "semaflow_session_2026"  # In production, use env variable
    return hashlib.sha256(f"{username}:{timestamp}:{secret}".encode()).hexdigest()[:16]


def init_session():
    """
    Initialize session state from query params (simulating persistent session).
    Call this early in app initialization.
    """
    # Default values
    st.session_state.setdefault("authenticated", False)
    st.session_state.setdefault("username", "")
    st.session_state.setdefault("full_name", "")
    st.session_state.setdefault("session_start", 0)
    
    # Try to restore session from query params
    params = st.query_params
    
    if "session" in params and "user" in params and "ts" in params:
        try:
            stored_user = params["user"]
            stored_ts = int(params["ts"])
            stored_hash = params["session"]
            
            # Verify session hasn't expired
            if time.time() - stored_ts > SESSION_TIMEOUT:
                # Session expired
                clear_session()
                return
            
            # Verify session hash
            expected_hash = _hash_session(stored_user, stored_ts)
            if stored_hash == expected_hash:
                # Valid session - restore
                st.session_state.authenticated = True
                st.session_state.username = stored_user
                st.session_state.full_name = params.get("name", stored_user)
                st.session_state.session_start = stored_ts
        except (ValueError, KeyError):
            # Invalid params - clear them
            clear_session()


def save_session(username: str, full_name: str):
    """
    Save session to query params (persists across refreshes).
    Call this after successful login.
    """
    timestamp = int(time.time())
    session_hash = _hash_session(username, timestamp)
    
    # Update session state
    st.session_state.authenticated = True
    st.session_state.username = username
    st.session_state.full_name = full_name
    st.session_state.session_start = timestamp
    
    # Persist in query params
    st.query_params.update({
        "session": session_hash,
        "user": username,
        "name": full_name,
        "ts": str(timestamp)
    })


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
    if time.time() - session_start > SESSION_TIMEOUT:
        # Session expired
        st.warning(f"⏱️ Your session has expired after {SESSION_TIMEOUT // 3600} hours. Please sign in again.")
        clear_session()
        return False
    
    return True
