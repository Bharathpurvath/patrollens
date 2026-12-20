"""Authentication, roles and sessions.

The problem statement's user model is two roles: an Investigating Officer who
works the cases, and an Administrator who manages accounts and the audit log but
is not permitted to do the investigative work. This module implements that, on
the local machine, with no external identity provider.

Choices made for a local deployment:

* Passwords are hashed with PBKDF2-HMAC-SHA256 from the standard library, with a
  per-user salt and a work factor recorded with the hash. bcrypt is the usual
  choice and is what the requirement document names; PBKDF2 is the standard
  library equivalent and avoids a compiled dependency on a district laptop.
* Sessions are opaque random tokens in an HttpOnly cookie, stored in the local
  database with an expiry. There is no JWT and nothing is signed with a shared
  secret that could leak.
* Every login, logout, failed attempt and user change is written to the audit log.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from .db import audit, connect, now

ROLES = ("investigating_officer", "administrator")
ROLE_LABELS = {
    "investigating_officer": "Investigating Officer",
    "administrator": "Administrator",
}
SESSION_COOKIE = "pl_session"
SESSION_HOURS = 8
PBKDF2_ROUNDS = 260000


# --------------------------------------------------------------------------- #
# Password hashing
# --------------------------------------------------------------------------- #

def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 salt.encode("utf-8"), PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt, expected = stored.split("$", 3)
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 salt.encode("utf-8"), int(rounds))
    return hmac.compare_digest(digest.hex(), expected)


# --------------------------------------------------------------------------- #
# Users
# --------------------------------------------------------------------------- #

def create_user(username: str, password: str, role: str, display_name: str = "",
                actor: str = "system") -> Dict:
    username = (username or "").strip().lower()
    if not username or len(password) < 10:
        raise ValueError("A username is required and the password must be at least 10 characters.")
    if role not in ROLES:
        raise ValueError(f"Role must be one of {', '.join(ROLES)}.")
    conn = connect()
    try:
        existing = conn.execute("SELECT username FROM users WHERE username = ?", (username,)).fetchone()
        if existing:
            raise ValueError("That username already exists.")
        conn.execute(
            """INSERT INTO users (username, display_name, password_hash, role, active, created_at)
               VALUES (?,?,?,?,1,?)""",
            (username, display_name or username, hash_password(password), role, now()),
        )
        audit(conn, actor, "user_created", "user", username, {"role": role})
        conn.commit()
    finally:
        conn.close()
    return {"username": username, "role": role, "display_name": display_name or username}


def set_password(username: str, password: str, actor: str = "system") -> None:
    if len(password) < 10:
        raise ValueError("The password must be at least 10 characters.")
    conn = connect()
    try:
        conn.execute("UPDATE users SET password_hash = ? WHERE username = ?",
                     (hash_password(password), username.lower()))
        conn.execute("DELETE FROM sessions WHERE username = ?", (username.lower(),))
        audit(conn, actor, "password_changed", "user", username)
        conn.commit()
    finally:
        conn.close()


def set_active(username: str, active: bool, actor: str = "system") -> None:
    conn = connect()
    try:
        conn.execute("UPDATE users SET active = ? WHERE username = ?",
                     (1 if active else 0, username.lower()))
        if not active:
            conn.execute("DELETE FROM sessions WHERE username = ?", (username.lower(),))
        audit(conn, actor, "user_updated", "user", username, {"active": bool(active)})
        conn.commit()
    finally:
        conn.close()


def list_users() -> list:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT username, display_name, role, active, created_at FROM users ORDER BY username"
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def bootstrap_users() -> Optional[Dict]:
    """Create the first administrator and the first officer on a fresh database.

    Returns {role: (username, password)} so the caller can show the passwords
    once. Nothing is stored in plain text.
    """
    conn = connect()
    try:
        count = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    finally:
        conn.close()
    if count:
        return None
    created: Dict = {}
    for username, role, label in (("admin", "administrator", "System administrator"),
                                  ("officer", "investigating_officer", "Investigating Officer")):
        password = secrets.token_urlsafe(12)
        create_user(username, password, role, label, actor="installer")
        created[role] = (username, password)
    return created


def bootstrap_admin() -> Optional[str]:
    """Create the first administrator if there are no users yet.

    Returns the generated password so the installer can show it once. It is not
    stored anywhere in plain text.
    """
    conn = connect()
    try:
        count = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
    finally:
        conn.close()
    if count:
        return None
    password = secrets.token_urlsafe(12)
    create_user("admin", password, "administrator", "System administrator", actor="installer")
    return password


# --------------------------------------------------------------------------- #
# Sessions
# --------------------------------------------------------------------------- #

def login(username: str, password: str, ip: str = "") -> Optional[Dict]:
    username = (username or "").strip().lower()
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if not row or not row["active"] or not verify_password(password, row["password_hash"]):
            audit(conn, username or "unknown", "login_failed", "user", username,
                  {"ip": ip, "reason": "bad_credentials_or_inactive"})
            conn.commit()
            return None
        token = secrets.token_urlsafe(32)
        expires = (datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)).isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO sessions (token, username, created_at, expires_at, ip) VALUES (?,?,?,?,?)",
            (token, username, now(), expires, ip),
        )
        audit(conn, username, "login", "user", username, {"ip": ip})
        conn.commit()
        return {"token": token, "expires_at": expires, "username": username,
                "role": row["role"], "display_name": row["display_name"]}
    finally:
        conn.close()


def logout(token: str, actor: str = "") -> None:
    conn = connect()
    try:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        audit(conn, actor or "unknown", "logout", "session", token[:8])
        conn.commit()
    finally:
        conn.close()


def session_user(token: str) -> Optional[Dict]:
    if not token:
        return None
    conn = connect()
    try:
        row = conn.execute(
            """SELECT s.token, s.username, s.expires_at, u.role, u.display_name, u.active
               FROM sessions s JOIN users u ON u.username = s.username
               WHERE s.token = ?""",
            (token,),
        ).fetchone()
        if not row or not row["active"]:
            return None
        try:
            expiry = datetime.fromisoformat(row["expires_at"])
        except ValueError:
            return None
        if expiry < datetime.now(timezone.utc):
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
            return None
        return {"username": row["username"], "role": row["role"],
                "display_name": row["display_name"], "token": row["token"]}
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Permissions
# --------------------------------------------------------------------------- #

INVESTIGATIVE = {
    "ingest", "assess", "review", "notice", "monitor", "feeds", "export",
}


def permitted(role: str, action: str) -> bool:
    """The administrator manages accounts and reads the audit log; the officer
    does the investigative work. Neither can do the other's job."""
    if role == "administrator":
        return action in {"users", "audit", "read", "export_audit"}
    if role == "investigating_officer":
        return action in INVESTIGATIVE | {"read", "audit_read"}
    return False
