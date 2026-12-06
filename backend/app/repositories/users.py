from typing import List, Optional, Tuple, Dict, Any
from psycopg2.extras import RealDictCursor
from .database import get_conn, put_conn

SQL_INSERT_USER = """
INSERT INTO users (email, name, password_hash) VALUES (%s, %s, %s)
RETURNING id, email, name;
"""

SQL_LIST_USERS = """
SELECT id, email, name FROM users ORDER BY id ASC;
"""

SQL_GET_USER = """
SELECT id, email, name FROM users WHERE id = %s;
"""

SQL_GET_USER_BY_EMAIL = """
SELECT id, email, name, password_hash FROM users WHERE lower(email) = %s;
"""


def normalize_email(email: str) -> str:
    return email.strip().lower()


def create_user(email: str, name: str, password_hash: str) -> Tuple[int, str, str]:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    SQL_INSERT_USER,
                    (normalize_email(email), name, password_hash),
                )
                row = cur.fetchone()
                return row
    finally:
        put_conn(conn)


def list_users() -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_LIST_USERS)
            return cur.fetchall()
    finally:
        put_conn(conn)


def get_user(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_GET_USER, (user_id,))
            return cur.fetchone()
    finally:
        put_conn(conn)


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_GET_USER_BY_EMAIL, (normalize_email(email),))
            return cur.fetchone()
    finally:
        put_conn(conn)
