from datetime import datetime, timedelta

from psycopg2.extras import RealDictCursor

from .database import get_conn, put_conn

SQL_LIST_CATALOG = """
SELECT category, protein_g, carbs_g, fat_g
FROM nutrition_catalog
ORDER BY category ASC;
"""

SQL_GET_TARGETS = """
SELECT protein_g, carbs_g, fat_g, max_portions_per_day
FROM diet_targets
WHERE user_id = %s;
"""

SQL_SAVE_TARGETS = """
INSERT INTO diet_targets (
    user_id, protein_g, carbs_g, fat_g, max_portions_per_day
) VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (user_id) DO UPDATE SET
    protein_g = EXCLUDED.protein_g,
    carbs_g = EXCLUDED.carbs_g,
    fat_g = EXCLUDED.fat_g,
    max_portions_per_day = EXCLUDED.max_portions_per_day
RETURNING protein_g, carbs_g, fat_g, max_portions_per_day;
"""

SQL_LIST_FRIDGE = """
SELECT id, name, category, portions, purchased_at, expires_at
FROM fridge_items
WHERE user_id = %s
ORDER BY purchased_at ASC, id ASC;
"""

SQL_INSERT_FRIDGE = """
INSERT INTO fridge_items (
    user_id, name, category, portions, purchased_at, expires_at
) VALUES (%s, %s, %s, %s, %s, %s)
RETURNING id, name, category, portions, purchased_at, expires_at;
"""

SQL_GET_FRIDGE = """
SELECT id, name, category, portions, purchased_at, expires_at
FROM fridge_items
WHERE id = %s AND user_id = %s
FOR UPDATE;
"""

SQL_UPDATE_FRIDGE_PORTIONS = """
UPDATE fridge_items
SET portions = %s
WHERE id = %s AND user_id = %s;
"""

SQL_DELETE_FRIDGE = """
DELETE FROM fridge_items
WHERE id = %s AND user_id = %s
RETURNING id;
"""

SQL_INSERT_CONSUMPTION = """
INSERT INTO consumption_log (user_id, name, category, portions, consumed_at)
VALUES (%s, %s, %s, %s, %s);
"""

SQL_SUM_CONSUMPTION = """
SELECT COALESCE(SUM(portions), 0) AS portions
FROM consumption_log
WHERE user_id = %s AND name = %s AND consumed_at >= %s;
"""

SQL_UPSERT_SETPOINT = """
INSERT INTO ingredient_setpoints (user_id, name, category, portions, status)
VALUES (%s, %s, %s, %s, 'proposed')
ON CONFLICT (user_id, name) DO UPDATE
SET portions = EXCLUDED.portions, category = EXCLUDED.category
WHERE ingredient_setpoints.status = 'proposed';
"""

SQL_LIST_CONSUMPTION = """
SELECT name, category, portions, consumed_at
FROM consumption_log
WHERE user_id = %s AND consumed_at >= %s
ORDER BY consumed_at ASC;
"""

SQL_LIST_SETPOINTS = """
SELECT id, name, category, portions, status
FROM ingredient_setpoints
WHERE user_id = %s
ORDER BY name ASC;
"""

SQL_SET_SETPOINT_STATUS = """
UPDATE ingredient_setpoints
SET status = %s
WHERE id = %s AND user_id = %s AND status = 'proposed'
RETURNING id, name, category, portions, status;
"""


def list_catalog() -> list[dict]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_LIST_CATALOG)
            return cur.fetchall()
    finally:
        put_conn(conn)


def get_targets(user_id: int) -> dict | None:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_GET_TARGETS, (user_id,))
            return cur.fetchone()
    finally:
        put_conn(conn)


def save_targets(
    user_id: int,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
    max_portions_per_day: int,
) -> dict:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    SQL_SAVE_TARGETS,
                    (user_id, protein_g, carbs_g, fat_g, max_portions_per_day),
                )
                return cur.fetchone()
    finally:
        put_conn(conn)


def list_fridge_items(user_id: int) -> list[dict]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_LIST_FRIDGE, (user_id,))
            return cur.fetchall()
    finally:
        put_conn(conn)


def create_fridge_item(
    user_id: int,
    name: str,
    category: str,
    portions: float,
    purchased_at: datetime,
    expires_at: datetime,
) -> dict:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    SQL_INSERT_FRIDGE,
                    (user_id, name, category, portions, purchased_at, expires_at),
                )
                return cur.fetchone()
    finally:
        put_conn(conn)


def discard_fridge_item(user_id: int, item_id: int) -> int | None:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(SQL_DELETE_FRIDGE, (item_id, user_id))
                row = cur.fetchone()
                return row[0] if row else None
    finally:
        put_conn(conn)


def list_consumption(user_id: int, since: datetime) -> list[dict]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_LIST_CONSUMPTION, (user_id, since))
            return cur.fetchall()
    finally:
        put_conn(conn)


def list_setpoints(user_id: int) -> list[dict]:
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_LIST_SETPOINTS, (user_id,))
            return cur.fetchall()
    finally:
        put_conn(conn)


def set_setpoint_status(user_id: int, setpoint_id: int, status: str) -> dict | None:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(SQL_SET_SETPOINT_STATUS, (status, setpoint_id, user_id))
                return cur.fetchone()
    finally:
        put_conn(conn)


def consume_fridge_item(
    user_id: int, item_id: int, portions: float, consumed_at: datetime
) -> dict:
    conn = get_conn()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(SQL_GET_FRIDGE, (item_id, user_id))
                row = cur.fetchone()
                if row is None:
                    return {"status": "missing"}
                available = float(row["portions"])
                if portions > available + 1e-6:
                    return {"status": "too_many"}
                remaining = round(available - portions, 2)
                if remaining <= 0:
                    cur.execute(SQL_DELETE_FRIDGE, (item_id, user_id))
                    remaining = 0
                    removed = True
                else:
                    cur.execute(
                        SQL_UPDATE_FRIDGE_PORTIONS, (remaining, item_id, user_id)
                    )
                    removed = False
                cur.execute(
                    SQL_INSERT_CONSUMPTION,
                    (user_id, row["name"], row["category"], portions, consumed_at),
                )
                week_start = consumed_at - timedelta(days=7)
                cur.execute(SQL_SUM_CONSUMPTION, (user_id, row["name"], week_start))
                eaten = float(cur.fetchone()["portions"])
                cur.execute(
                    SQL_UPSERT_SETPOINT,
                    (user_id, row["name"], row["category"], round(eaten, 2)),
                )
                return {
                    "status": "ok",
                    "name": row["name"],
                    "portions": portions,
                    "remaining_portions": remaining,
                    "removed": removed,
                }
    finally:
        put_conn(conn)
