"""
auth_service.py
---------------
User authentication backed by PostgreSQL.

Environment variables (with defaults for local dev):
    DB_HOST      localhost
    DB_PORT      5432
    DB_NAME      semaflow_db
    DB_USER      semaflow
    DB_PASSWORD  semaflow_secret
"""

import os
from typing import Optional

import bcrypt
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()

_DB_CONFIG = {
    "host":     os.getenv("DB_HOST",     "localhost"),
    "port":     int(os.getenv("DB_PORT", "5433")),
    "dbname":   os.getenv("DB_NAME",     "semaflow_db"),
    "user":     os.getenv("DB_USER",     "semaflow"),
    "password": os.getenv("DB_PASSWORD", "semaflow_secret"),
}


def _conn():
    return psycopg2.connect(**_DB_CONFIG, cursor_factory=psycopg2.extras.RealDictCursor)


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt(12)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ---------------------------------------------------------------------------
# Auth actions
# ---------------------------------------------------------------------------

def authenticate(username: str, password: str) -> Optional[dict]:
    """Return user dict on success, None on failure."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, email, full_name, password_hash "
                "FROM users WHERE username = %s",
                (username,),
            )
            row = cur.fetchone()

    if not row:
        return None
    user = dict(row)
    if not verify_password(password, user["password_hash"]):
        return None
    return user


def get_all_users() -> list:
    """Return all users as a list of dicts (no password_hash)."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, email, full_name FROM users ORDER BY id"
            )
            rows = cur.fetchall()
    return [dict(r) for r in rows]


def create_user(username: str, email: str, full_name: str, password: str) -> dict:
    """
    Insert a new user. Raises ValueError on duplicate username or email.
    Returns the created user dict (no password_hash).
    Initializes user's component state with clean defaults.
    """
    hashed = hash_password(password)
    try:
        with _conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (full_name, email, username, password_hash)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, username, email, full_name
                    """,
                    (full_name, email, username, hashed),
                )
                row = cur.fetchone()
            conn.commit()
        
        user_data = dict(row)
        
        # Initialize clean component state for new user
        _initialize_user_state(username)
        
        return user_data
    except psycopg2.errors.UniqueViolation as exc:
        raise ValueError(str(exc)) from exc


def _initialize_user_state(username: str) -> None:
    """
    Initialize a clean component state for a new user.
    This ensures each user starts with zero deployments.
    """
    from pathlib import Path
    from ..services.state_service import StateService
    
    # Get repo root (go up from backend/app/services to project root)
    repo_root = Path(__file__).resolve().parents[3]
    state_service = StateService(repo_root)
    
    # Ensure user has all default components in 'remaining' state
    state_service._ensure_user_components(username)
