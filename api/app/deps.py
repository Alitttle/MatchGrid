"""FastAPI 依赖：每请求独立数据库连接与已认证用户。"""
from __future__ import annotations

import sqlite3
from typing import Iterator

from fastapi import Request

from . import security
from .config import settings


def get_conn() -> Iterator[sqlite3.Connection]:
    from .db import connect

    conn = connect(settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


from fastapi import Depends  # noqa: E402


def current_user(request: Request, conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return security.current_user(conn, request.cookies.get(security.COOKIE))
