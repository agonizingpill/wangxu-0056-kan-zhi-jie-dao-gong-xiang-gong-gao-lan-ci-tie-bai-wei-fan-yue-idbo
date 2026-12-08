"""Bind a placement draft and audience exposure to the certified notice period."""
from core.errors import DomainError
from domain.board_directory import board
from domain.notice_permits import get as permit, require_window


def start(conn, body, actor):
    notice = permit(conn, body.notice)
    board(conn, notice["board"], lock=True)
    require_window(notice, body.starts_at, body.ends_at)
    return conn.execute(
        """
        INSERT INTO placement_plans(code,notice,starts_at,ends_at,estimated_visits,rainy,requested_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """, (body.code, body.notice, body.starts_at, body.ends_at, body.estimated_visits, body.rainy, actor),
    ).fetchone()


def get(conn, code, lock=False):
    query = "SELECT * FROM placement_plans WHERE code=%s"
    if lock:
        query += " FOR UPDATE"
    plan = conn.execute(query, (code,)).fetchone()
    if plan is None:
        raise DomainError(404, "Audience placement plan not found")
    return plan


def locked(conn, code):
    draft = get(conn, code)
    permit_row = permit(conn, draft["notice"])
    board(conn, permit_row["board"], lock=True)
    return get(conn, code, lock=True), permit_row
