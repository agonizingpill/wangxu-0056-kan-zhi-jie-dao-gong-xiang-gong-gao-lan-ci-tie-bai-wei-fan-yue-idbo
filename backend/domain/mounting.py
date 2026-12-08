"""Mount a permit-backed tile without occupying another notice or reserve rail."""
from core.errors import DomainError
from domain.board_directory import slot
from domain.flip_history import fingerprint, history
from domain.notice_permits import require_publish_order, require_window
from domain.placement_plans import locked
from domain.slot_policy import check


def approve(conn, code, proposal, actor):
    plan, notice = locked(conn, code)
    physical = slot(conn, notice["board"], proposal.slot)
    require_window(notice, plan["starts_at"], plan["ends_at"])
    check(conn, notice, physical, plan)
    require_publish_order(conn, notice, plan["starts_at"])
    task = conn.execute("SELECT kind,status,result FROM jobs WHERE id=%s", (proposal.model_job,)).fetchone()
    if not task or task["kind"] != "predict_board_flips" or task["status"] != "succeeded":
        raise DomainError(409, "A completed count forecast is required")
    result = task["result"]
    if result["plan"] != code or physical["code"] not in {c["slot"] for c in result["candidates"]}:
        raise DomainError(409, "Count forecast does not support this plan and magnetic position")
    if result["training_sha256"] != fingerprint(history(conn, notice["board"])):
        raise DomainError(409, "Board observation history changed; refresh this placement forecast")
    return conn.execute(
        """
        INSERT INTO posted_tiles(plan,notice,slot,model_job,mounting_ref,signed_by)
        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *
        """, (code, notice["code"], physical["code"], proposal.model_job, proposal.mounting_ref, actor),
    ).fetchone()


def for_plan(conn, code):
    return conn.execute("SELECT * FROM posted_tiles WHERE plan=%s", (code,)).fetchone()
