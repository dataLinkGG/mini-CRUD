from typing import List, Optional
from psycopg2.extras import RealDictCursor
from .database import get_conn, put_conn

SQL_INSERT_TASK = """
INSERT INTO tasks (name, value, scheduled_to, executed_at, user_id)
VALUES (%s, %s, %s, %s, %s)
RETURNING id, name, value, created_at, scheduled_to, executed_at, user_id;
"""

SQL_LIST_TASKS = """
SELECT id, name, value, created_at, scheduled_to, executed_at
FROM tasks
WHERE user_id = %s
ORDER BY id ASC;
"""

SQL_GET_TASK = """
SELECT id, name, value, created_at, scheduled_to, executed_at
FROM tasks WHERE id = %s;
"""

SQL_UPDATE_TASK_NAME = """
UPDATE tasks
SET name = %s
WHERE id = %s AND user_id = %s
RETURNING id, name, value, created_at, scheduled_to, executed_at;
"""

SQL_DELETE_TASK = """
DELETE FROM tasks WHERE id = %s AND user_id = %s RETURNING id;
"""


def create_task(
    name: str, value: Optional[float], scheduled_to, executed_at, user_id
) -> dict:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    SQL_INSERT_TASK, (name, value, scheduled_to, executed_at, user_id)
                )
                return cur.fetchone()
    finally:
        put_conn(conn)


def list_tasks(user_id: int) -> List[dict]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_LIST_TASKS, (user_id,))
            return cur.fetchall()
    finally:
        put_conn(conn)


def get_task(task_id: int) -> Optional[dict]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_GET_TASK, (task_id,))
            return cur.fetchone()
    finally:
        put_conn(conn)


def update_task_name(task_id: int, name: str, user_id: int) -> Optional[dict]:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(SQL_UPDATE_TASK_NAME, (name, task_id, user_id))
                return cur.fetchone()
    finally:
        put_conn(conn)


def delete_task(task_id: int, user_id: int) -> Optional[int]:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(SQL_DELETE_TASK, (task_id, user_id))
                row = cur.fetchone()
                return row[0] if row else None
    finally:
        put_conn(conn)
