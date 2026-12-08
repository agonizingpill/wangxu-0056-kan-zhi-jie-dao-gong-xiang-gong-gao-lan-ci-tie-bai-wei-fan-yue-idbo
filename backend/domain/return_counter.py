"""Release a physical rail and feed an intact tile's return counts into its next fit."""
from core.errors import DomainError
from domain.mounting import for_plan as mounting_for_plan
from domain.placement_plans import locked


def receive(conn, code, report, actor):
    plan, notice = locked(conn, code)
    mounted = mounting_for_plan(conn, code)
    if mounted is None:
        raise DomainError(409, "Receive counters only from a signed physical placement")
    if report.retrieved_at <= plan["starts_at"]:
        raise DomainError(409, "Return clock must follow the posted start")
    late = report.retrieved_at > plan["ends_at"]
    result = conn.execute(
        """
        INSERT INTO tile_returns(plan,removal_ref,retrieved_at,visits,flips,tile_intact,late,recorded_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *
        """, (code, report.removal_ref, report.retrieved_at, report.visits, report.flips, report.tile_intact, late, actor),
    ).fetchone()
    if report.tile_intact and not late:
        conn.execute(
            """
            INSERT INTO flip_histories(source_ref,board,slot,category,visits,flips,rainy)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, ("return/" + report.removal_ref, notice["board"], mounted["slot"], notice["category"],
                  report.visits, report.flips, plan["rainy"]),
        )
    return result


def for_plan(conn, code):
    return conn.execute("SELECT * FROM tile_returns WHERE plan=%s", (code,)).fetchone()
