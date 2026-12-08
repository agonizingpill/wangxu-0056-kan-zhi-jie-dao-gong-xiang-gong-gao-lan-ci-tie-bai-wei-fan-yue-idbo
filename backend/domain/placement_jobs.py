"""Estimate count potential for every eligible magnetic slot."""
from core.jobs import enqueue
from domain.board_directory import slots
from domain.flip_history import history
from domain.negative_binomial import learn, predict
from domain.placement_plans import locked
from domain.slot_policy import failure


def submit(conn, code):
    locked(conn, code)
    return enqueue(conn, "predict_board_flips", {"plan": code})


def calculate(conn, code):
    plan, notice = locked(conn, code)
    coeff, report = learn(history(conn, notice["board"]))
    candidates = [
        {"slot": rail["code"], "visibility": rail["visibility"], "estimated_flips": predict(coeff, rail, notice, plan)}
        for rail in slots(conn, notice["board"]) if failure(notice, rail) is None
    ]
    candidates.sort(key=lambda item: (-item["estimated_flips"], item["slot"]))
    return {"plan": code, "estimated_visits": plan["estimated_visits"], "candidates": candidates, **report}
