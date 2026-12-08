"""Protect the emergency rail and fit a tile within the board's usable clearance."""
from core.errors import DomainError


def failure(notice, slot):
    if slot["emergency_only"] != (notice["category"] == "emergency"):
        return "Reserved emergency rail is separate from regular placement"
    if notice["tile_width_mm"] > slot["clear_width_mm"]:
        return "Tile width exceeds the physical magnetic slot"
    return None


def check(conn, notice, slot, plan):
    problem = failure(notice, slot)
    if problem:
        raise DomainError(409, problem)
    collision = conn.execute(
        """
        SELECT 1 FROM posted_tiles t JOIN placement_plans p ON p.code=t.plan
        LEFT JOIN tile_returns r ON r.plan=p.code WHERE t.slot=%s AND p.starts_at<%s
        AND (r.plan IS NULL OR r.retrieved_at>%s) LIMIT 1
        """, (slot["code"], plan["ends_at"], plan["starts_at"]),
    ).fetchone()
    if collision:
        raise DomainError(409, "This slot still holds another notice during the requested placement")
