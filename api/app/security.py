"""认证与会话：同源 Cookie 会话，服务端可撤销；浏览器角色名不参与授权。"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timedelta, UTC

from . import errors
from .db import one

COOKIE = "xh_session"
ITERATIONS = 600_000


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return f"{ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        parts = stored.split("$")
        if len(parts) == 2:
            salt, digest = parts
            rounds = 60_000
        else:
            count, salt, digest = parts
            if count != str(ITERATIONS):
                return False
            rounds = ITERATIONS
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), rounds)
    except ValueError:
        return False
    return hmac.compare_digest(candidate.hex(), digest)


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def ts(dt: datetime | None = None) -> str:
    return (dt or now()).isoformat(timespec="microseconds")


def create_session(conn: sqlite3.Connection, account_id: str, hours: int) -> tuple[str, str]:
    sid = secrets.token_urlsafe(32)
    expires = now() + timedelta(hours=hours)
    conn.execute(
        "INSERT INTO session (id, account_id, created_at, expires_at, revoked) VALUES (?,?,?,?,0)",
        (sid, account_id, ts(), ts(expires)),
    )
    return sid, ts(expires)


def revoke_session(conn: sqlite3.Connection, sid: str) -> None:
    conn.execute("UPDATE session SET revoked=1 WHERE id=?", (sid,))


def current_user(conn: sqlite3.Connection, sid: str | None) -> dict:
    """校验会话、账号状态；每次请求重新读取授权，撤权立即生效。"""
    if not sid:
        raise errors.unauthorized("未登录")
    row = one(
        conn,
        """
        SELECT s.id sid, s.expires_at, s.revoked, s.active_role,
               a.id, a.org_id, a.name, a.username, a.enabled
        FROM session s JOIN account a ON a.id = s.account_id
        WHERE s.id = ?
        """,
        (sid,),
    )
    if row is None or row["revoked"]:
        raise errors.unauthorized()
    if row["expires_at"] < ts():
        raise errors.unauthorized("会话已过期，请重新登录")
    if not row["enabled"]:
        raise errors.unauthorized("账号已停用")
    grants = conn.execute(
        "SELECT role, org_id, valid_to FROM grant_role WHERE account_id=?",
        (row["id"],),
    ).fetchall()
    roles = [g["role"] for g in grants if g["org_id"]==row["org_id"] and (not g["valid_to"] or g["valid_to"] >= ts())]
    if row["active_role"] not in roles:
        raise errors.unauthorized("角色授权已失效，请重新登录")
    return {
        "id": row["id"],
        "name": row["name"],
        "username": row["username"],
        "org_id": row["org_id"],
        "tenant_id":"default",
        "brand":dict(one(conn,"SELECT name,logo,color FROM tenant WHERE id='default'")),
        "roles": [row["active_role"]],
        "role": row["active_role"],
        "grants": roles,
        "is_super_admin": row["active_role"] == "admin" and bool(one(conn,
            "SELECT 1 FROM platform_admin WHERE account_id=?", (row["id"],))),
        "org": one(conn,"SELECT name FROM org WHERE id=?",(row["org_id"],))["name"],
    }
