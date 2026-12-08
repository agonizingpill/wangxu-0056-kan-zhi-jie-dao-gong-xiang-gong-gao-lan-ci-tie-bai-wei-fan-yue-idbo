"""Expose public board rails, permits and measured historical flip counts."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import board_directory, flip_history, notice_permits
from domain.contracts import HistoryInput, NoticeInput

router = APIRouter(tags=["磁槽、公示档期和观测"])


@router.get("/street-boards/{code}")
def board(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return {"board": board_directory.board(conn, code), "slots": board_directory.slots(conn, code),
                "notices": conn.execute(
                    "SELECT * FROM permit_notices WHERE board=%s ORDER BY priority_rank LIMIT 70", (code,),
                ).fetchall()}


@router.post("/permit-notices", status_code=201)
def register(body: NoticeInput, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return notice_permits.register(conn, body)


@router.get("/street-boards/{code}/flip-history")
def history(code: str, _actor=Depends(allow())):
    with transaction() as conn:
        board_directory.board(conn, code)
        return {"history": flip_history.history(conn, code)}


@router.post("/street-boards/{code}/flip-history", status_code=201)
def add_history(code: str, body: HistoryInput, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return flip_history.add(conn, code, body)
