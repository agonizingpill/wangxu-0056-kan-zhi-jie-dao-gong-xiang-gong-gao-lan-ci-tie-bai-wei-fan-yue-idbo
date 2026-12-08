"""Resolve a public board and its physically available magnetic rail."""
from core.errors import DomainError


def board(conn, code, lock=False):
    query = "SELECT * FROM street_boards WHERE code=%s"
    if lock:
        query += " FOR UPDATE"
    row = conn.execute(query, (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Public notice board not found")
    return row


def slots(conn, board_code):
    return conn.execute("SELECT * FROM magnetic_slots WHERE board=%s ORDER BY code", (board_code,)).fetchall()


def slot(conn, board_code, code):
    row = conn.execute("SELECT * FROM magnetic_slots WHERE code=%s AND board=%s", (code, board_code)).fetchone()
    if row is None:
        raise DomainError(409, "Requested magnetic slot is on a different board")
    return row
