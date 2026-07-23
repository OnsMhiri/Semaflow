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

_PERSISTENT_UI_KEYS = {
    "dark_mode",
}


def _clear_transient_ui_state() -> None:
    """Remove page-specific runtime state so old workflow/errors don't leak across accounts."""
    for key in list(st.session_state.keys()):
        if key in _PERSISTENT_UI_KEYS:
            continue
        st.session_state.pop(key, None)


def _hash_session(username: str, timestamp: int) -> str:
    """Create a simple session hash (NOT cryptographically secure, for demo only)."""
    secret = "semaflow_session_2026"  # In production, use env variable
    return hashlib.sha256(f"{username}:{timestamp}:{secret}".encode()).hexdigest()[:16]


import base64
import json

def _encode_session_data(username: str, full_name: str, timestamp: int) -> str:
    """Base64 encode the session data so it's not plainly visible in the URL."""
    payload = json.dumps({"u": username, "n": full_name, "t": timestamp})
    return base64.urlsafe_b64encode(payload.encode()).decode()

def _decode_session_data(data_str: str) -> tuple[Optional[str], Optional[str], Optional[int]]:
    """Decode the base64 session data."""
    try:
        payload = json.loads(base64.urlsafe_b64decode(data_str.encode()).decode())
        return payload.get("u"), payload.get("n"), payload.get("t")
    except Exception:
        return None, None, None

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
    
    # Backward compatibility: If old plaintext params are still in the URL, migrate them
    if "session" in params and "user" in params and "ts" in params and "data" not in params:
        try:
            encoded = _encode_session_data(params["user"], params.get("name", ""), int(params["ts"]))
            st.query_params["data"] = encoded
            params = st.query_params # reload
        except Exception:
            pass

    # Clean up old plaintext params so they disappear from the URL
    for old_key in ["user", "name", "ts"]:
        if old_key in st.query_params:
            del st.query_params[old_key]
    
    if "session" in params and "data" in params:
        stored_user, stored_name, stored_ts = _decode_session_data(params["data"])
        stored_hash = params["session"]
        
        if stored_user and stored_ts:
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
                st.session_state.full_name = stored_name or stored_user
                st.session_state.session_start = stored_ts
                return
                
        # Invalid params - clear them
        clear_session()


def save_session(username: str, full_name: str):
    """
    Save session to query params (persists across refreshes).
    Call this after successful login.
    """
    timestamp = int(time.time())
    session_hash = _hash_session(username, timestamp)
    encoded_data = _encode_session_data(username, full_name, timestamp)
    
    _clear_transient_ui_state()

    # Update session state
    st.session_state.authenticated = True
    st.session_state.username = username
    st.session_state.full_name = full_name
    st.session_state.session_start = timestamp
    
    # Wipe any existing plaintext params completely before setting secure ones
    st.query_params.clear()
    
    # Persist in query params without exposing plaintext personal info
    st.query_params.update({
        "session": session_hash,
        "data": encoded_data
    })


def clear_session():
    """
    Clear session state and query params.
    Call this on logout.
    """
    _clear_transient_ui_state()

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
