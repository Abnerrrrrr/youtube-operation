"""
MySQL 连接助手 + 查询工具函数
供 FastAPI 路由统一调用
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

ROOT_DIR = Path(__file__).parent.parent
# 极简 .env 解析(避免引入 python-dotenv 依赖)
_env_path = ROOT_DIR / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _k, _v = _line.split("=", 1)
        os.environ.setdefault(_k.strip(), _v.strip())

MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DB = os.getenv("MYSQL_DB", "youtube_dashboard")


def get_connection():
    """每次新建一条连接(开发期足够;生产可换连接池)"""
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DB,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
    )


def query(sql: str, params: tuple = ()) -> list[dict]:
    """执行 SELECT,返回 list[dict]"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def query_one(sql: str, params: tuple = ()) -> dict | None:
    """执行 SELECT,返回第一行 dict"""
    rows = query(sql, params)
    return rows[0] if rows else None


def query_paginated(sql: str, params: tuple = (), page: int = 1, page_size: int = 20) -> dict:
    """对 SELECT 做 LIMIT/OFFSET 分页,返回 {data, total, page, page_size, total_pages}"""
    # 先查 total
    # 把外层 SELECT 包成子查询
    count_sql = f"SELECT COUNT(*) AS c FROM ({sql}) AS sub"
    total = query_one(count_sql, params)["c"]
    offset = (page - 1) * page_size
    page_sql = f"{sql} LIMIT {page_size} OFFSET {offset}"
    data = query(page_sql, params)
    total_pages = (total + page_size - 1) // page_size
    return {
        "data": data,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def serialize(rows: list[dict]) -> list[dict]:
    """把 datetime/Decimal/date 转 JSON 友好类型"""
    from datetime import date, datetime
    from decimal import Decimal
    out = []
    for r in rows:
        d = {}
        for k, v in r.items():
            if isinstance(v, (datetime, date)):
                d[k] = v.isoformat()
            elif isinstance(v, Decimal):
                d[k] = float(v)
            else:
                d[k] = v
        out.append(d)
    return out
