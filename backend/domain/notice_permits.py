"""Register authority, order and expiration independently from board traffic."""
from core.errors import DomainError
from domain.board_directory import board


def register(conn, form):
    board(conn, form.board, lock=True)
    return conn.execute(
        """
        INSERT INTO permit_notices(code,board,permit_ref,category,tile_width_mm,priority_rank,valid_from,valid_until)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """, (form.code, form.board, form.permit_ref, form.category, form.tile_width_mm,
              form.priority_rank, form.valid_from, form.valid_until),
    ).fetchone()


def get(conn, code):
    notice = conn.execute("SELECT * FROM permit_notices WHERE code=%s", (code,)).fetchone()
    if notice is None:
        raise DomainError(404, "Public notice permit not found")
    return notice


def require_window(notice, start, end):
    if start < notice["valid_from"] or end > notice["valid_until"]:
        raise DomainError(409, "Display period exceeds the approved notice's validity window")


def require_publish_order(conn, notice, starts_at):
    if notice["category"] == "emergency":
        return
    next_in_line = conn.execute(
        """
        SELECT n.code FROM permit_notices n LEFT JOIN posted_tiles t ON t.notice=n.code
        LEFT JOIN placement_plans p ON p.code=t.plan
        WHERE n.board=%s AND n.priority_rank<%s AND n.category<>'emergency'
        AND n.valid_from<=%s AND n.valid_until>%s AND (t.notice IS NULL OR p.starts_at>%s)
        ORDER BY n.priority_rank LIMIT 1
        """, (notice["board"], notice["priority_rank"], starts_at, starts_at, starts_at),
    ).fetchone()
    if next_in_line:
        raise DomainError(409, f"Earlier valid notice must be mounted first: {next_in_line['code']}")
