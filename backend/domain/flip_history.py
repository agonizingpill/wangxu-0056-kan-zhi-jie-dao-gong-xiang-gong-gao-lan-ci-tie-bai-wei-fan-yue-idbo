"""Keep historical touch counts tied to measured audience exposure and an exact slot."""
from hashlib import sha256
import json

from domain.board_directory import board, slot


def add(conn, board_code, body):
    board(conn, board_code, lock=True)
    slot(conn, board_code, body.slot)
    row = conn.execute(
        """
        INSERT INTO flip_histories(source_ref,board,slot,category,visits,flips,rainy)
        VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (source_ref) DO NOTHING RETURNING *
        """, (body.source_ref, board_code, body.slot, body.category, body.visits, body.flips, body.rainy),
    ).fetchone()
    if row is None:
        # Same shift reading submitted again: return the stored row instead of
        # counting the retry twice.
        row = conn.execute(
            "SELECT * FROM flip_histories WHERE source_ref=%s", (body.source_ref,),
        ).fetchone()
    return row


def history(conn, board_code):
    # No row cap: once readings accumulate past a thousand, newly registered
    # shifts must still reach the estimator instead of being silently dropped.
    return conn.execute(
        """
        SELECT f.*,s.visibility FROM flip_histories f JOIN magnetic_slots s ON s.code=f.slot
        WHERE f.board=%s ORDER BY f.source_ref
        """, (board_code,),
    ).fetchall()


def fingerprint(records):
    return sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()
