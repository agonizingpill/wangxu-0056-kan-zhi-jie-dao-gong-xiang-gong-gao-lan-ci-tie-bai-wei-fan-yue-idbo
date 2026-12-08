"""Estimate count potential for every eligible magnetic slot."""
from core.jobs import enqueue
from domain.board_directory import slots
from domain.flip_history import history
from domain.negative_binomial import learn, predict
from domain.placement_plans import locked
from domain.slot_policy import failure

# A slot only counts as rising when its flip rate stayed lifted through each of
# the most recent shifts, so one spiked shift can never reorder the board.
RECENT_SHIFTS = 3
RISE_RATIO = 1.2


def rising_slots(rows):
    """Slots whose flip rate climbed above their own baseline for several shifts running."""
    by_slot = {}
    for row in rows:
        by_slot.setdefault(row["slot"], []).append(row["flips"] / row["visits"])
    boosted = set()
    for code, rates in by_slot.items():
        if len(rates) < RECENT_SHIFTS * 2:
            continue
        earlier = sorted(rates[:-RECENT_SHIFTS])
        mid = len(earlier) // 2
        baseline = earlier[mid] if len(earlier) % 2 else (earlier[mid - 1] + earlier[mid]) / 2
        if baseline > 0 and min(rates[-RECENT_SHIFTS:]) >= baseline * RISE_RATIO:
            boosted.add(code)
    return boosted


def submit(conn, code):
    locked(conn, code)
    return enqueue(conn, "predict_board_flips", {"plan": code})


def calculate(conn, code):
    plan, notice = locked(conn, code)
    rows = history(conn, notice["board"])
    coeff, report = learn(rows)
    boosted = rising_slots(rows)
    candidates = [
        {"slot": rail["code"], "visibility": rail["visibility"], "estimated_flips": predict(coeff, rail, notice, plan)}
        for rail in slots(conn, notice["board"]) if failure(notice, rail) is None
    ]
    candidates.sort(key=lambda item: (item["slot"] not in boosted, -item["estimated_flips"], item["slot"]))
    return {"plan": code, "estimated_visits": plan["estimated_visits"], "candidates": candidates,
            "rising": sorted(boosted), **report}
