"""Regression tests for the board-flip estimation entry.

Covers the duty-log requirements:
  * readings past the first thousand still reach the estimator (no silent cap);
  * a slot lifted for several shifts running leads the next candidate list,
    while a single spiked shift never reorders the board;
  * 20k readings are estimated within the 900 ms budget;
  * a resubmitted shift reading is stored once, never double-counted;
  * an issued candidate list is a snapshot tied to its training fingerprint.
"""
import math
import os
import time
from random import Random

os.environ.setdefault("DATABASE_URL", "postgresql://wangxu:wangxu-local-only@localhost:18135/wangxu")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("PROJECT_ID", "wangxu-0056")
os.environ.setdefault("JWT_SECRET", "local-demo-change-this-jwt-key-at-deployment")

import pytest  # noqa: E402

from domain import flip_history, placement_jobs  # noqa: E402
from domain.negative_binomial import learn, predict  # noqa: E402

SLOTS = ("RAIL-EYE", "RAIL-MID", "RAIL-EDGE", "RAIL-911")
VISIBILITY = {"RAIL-EYE": "eye", "RAIL-MID": "middle", "RAIL-EDGE": "edge", "RAIL-911": "eye"}
BASE_RATE = {"RAIL-EYE": 0.19, "RAIL-MID": 0.10, "RAIL-EDGE": 0.046, "RAIL-911": 0.19}

RAILS = [
    {"code": "RAIL-EYE", "board": "WY-STREET", "visibility": "eye", "clear_width_mm": 280, "emergency_only": False},
    {"code": "RAIL-MID", "board": "WY-STREET", "visibility": "middle", "clear_width_mm": 300, "emergency_only": False},
    {"code": "RAIL-EDGE", "board": "WY-STREET", "visibility": "edge", "clear_width_mm": 170, "emergency_only": False},
    {"code": "RAIL-911", "board": "WY-STREET", "visibility": "eye", "clear_width_mm": 310, "emergency_only": True},
]
PLAN = {"code": "PLAN-T1", "estimated_visits": 160, "rainy": False}
NOTICE = {"code": "NOTE-T1", "board": "WY-STREET", "category": "activity", "tile_width_mm": 150}


def make_rows(per_slot=40, rising=None, spike=None):
    """Deterministic shift readings; `rising` slot stays lifted for its last 3 shifts."""
    rows = []
    for slot_index, code in enumerate(SLOTS):
        for run in range(per_slot):
            visits = 100 + (run * 7 + slot_index * 13) % 120
            rate = BASE_RATE[code]
            if rising == code and run >= per_slot - 3:
                rate = 0.25
            rows.append({
                "source_ref": f"{code}-{run:05}", "board": "WY-STREET", "slot": code,
                "category": "emergency" if code == "RAIL-911" else ("activity" if run % 2 else "service"),
                "visits": visits, "flips": round(rate * visits), "rainy": run % 4 == 0,
                "visibility": VISIBILITY[code],
            })
        if spike == code:
            rows.append({
                "source_ref": f"{code}-{per_slot:05}", "board": "WY-STREET", "slot": code,
                "category": "service", "visits": 200, "flips": 200, "rainy": False,
                "visibility": VISIBILITY[code],
            })
    rows.sort(key=lambda row: row["source_ref"])
    return rows


def sample_poisson(rng, average):
    limit = math.exp(-average)
    roll = rng.random()
    count = 0
    while roll > limit:
        roll *= rng.random()
        count += 1
    return count


def make_noisy_rows(per_slot=28):
    """Gamma-Poisson readings with the seed's dispersion, mirroring domain.seed."""
    rng = Random(56201)
    rows = []
    for slot_index, code in enumerate(SLOTS):
        for run in range(per_slot):
            visits = 90 + (run * 13 + slot_index * 7) % 130
            average = BASE_RATE[code] * visits * (.82 if run % 4 == 0 else 1)
            noisy = rng.gammavariate(1 / .17, average * .17)
            rows.append({
                "source_ref": f"{code}-{run:05}", "board": "WY-STREET", "slot": code,
                "category": "emergency" if code == "RAIL-911" else ("activity" if run % 2 else "service"),
                "visits": visits, "flips": min(visits, sample_poisson(rng, noisy)),
                "rainy": run % 4 == 0, "visibility": VISIBILITY[code],
            })
    rows.sort(key=lambda row: row["source_ref"])
    return rows


def forecast(rows):
    """Run placement_jobs.calculate against stubbed plan, history and rails."""
    placement_jobs.locked = lambda conn, code: (PLAN, NOTICE)
    placement_jobs.history = lambda conn, board: rows
    placement_jobs.slots = lambda conn, board: RAILS
    return placement_jobs.calculate(None, PLAN["code"])


class FakeConn:
    """Minimal psycopg-style connection recording queries and replaying canned rows."""

    def __init__(self, stored=None, conflict=False):
        self.queries = []
        self.stored = stored
        self.conflict = conflict
        self.insert_calls = 0

    def execute(self, query, params=()):
        self.queries.append(query)
        return self

    def fetchone(self):
        query = self.queries[-1]
        if "FROM street_boards" in query:
            return {"code": "WY-STREET"}
        if "FROM magnetic_slots" in query:
            return {"code": "RAIL-EYE", "board": "WY-STREET"}
        if "INSERT INTO flip_histories" in query:
            self.insert_calls += 1
            return None if self.conflict else self.stored
        if "FROM flip_histories WHERE source_ref=" in query:
            return self.stored
        return None

    def fetchall(self):
        return []


# --- readings past the first thousand must reach the estimator -----------------

def test_history_query_has_no_row_cap():
    conn = FakeConn()
    flip_history.history(conn, "WY-STREET")
    assert "LIMIT" not in conn.queries[-1].upper()


# --- resubmitted shift readings are counted once -------------------------------

def test_add_returns_inserted_row():
    stored = {"source_ref": "SHIFT-7-RAIL-EYE", "flips": 31}
    conn = FakeConn(stored=stored)
    body = type("Body", (), {"source_ref": "SHIFT-7-RAIL-EYE", "slot": "RAIL-EYE",
                             "category": "service", "visits": 160, "flips": 31, "rainy": False})()
    assert flip_history.add(conn, "WY-STREET", body) is stored
    assert conn.insert_calls == 1
    assert "ON CONFLICT (source_ref) DO NOTHING" in conn.queries[2]


def test_add_retry_does_not_double_count():
    stored = {"source_ref": "SHIFT-7-RAIL-EYE", "flips": 31}
    conn = FakeConn(stored=stored, conflict=True)  # the shift reading already exists
    body = type("Body", (), {"source_ref": "SHIFT-7-RAIL-EYE", "slot": "RAIL-EYE",
                             "category": "service", "visits": 160, "flips": 31, "rainy": False})()
    row = flip_history.add(conn, "WY-STREET", body)
    assert conn.insert_calls == 1  # retried insert wrote nothing new
    assert "FROM flip_histories WHERE source_ref=" in conn.queries[-1]
    assert row is stored


# --- sustained rise leads the next candidate list; single spikes do not --------

def test_sustained_rise_leads_next_candidates():
    result = forecast(make_rows(rising="RAIL-EDGE"))
    assert result["rising"] == ["RAIL-EDGE"]
    assert result["candidates"][0]["slot"] == "RAIL-EDGE"


def test_single_spike_keeps_candidate_order():
    baseline = forecast(make_rows())
    spiked = forecast(make_rows(spike="RAIL-MID"))
    assert spiked["rising"] == []
    assert [c["slot"] for c in spiked["candidates"]] == [c["slot"] for c in baseline["candidates"]]


def test_quiet_history_keeps_model_order():
    result = forecast(make_rows())
    assert result["rising"] == []
    assert [c["slot"] for c in result["candidates"]] == ["RAIL-EYE", "RAIL-MID", "RAIL-EDGE"]


# --- issued candidates are a snapshot of their training set --------------------

def test_issued_candidates_carry_training_fingerprint():
    first = forecast(make_rows())
    again = forecast(make_rows())
    assert first == again  # deterministic for the same readings
    extended = forecast(make_rows(per_slot=41))
    assert extended["training_sha256"] != first["training_sha256"]


# --- model quality and the 900 ms budget at 20k readings -----------------------

def test_learn_recovers_slot_effects():
    _, report = learn(make_noisy_rows())
    eye, edge = report["coefficients"][1], report["coefficients"][2]
    assert eye > 0.3 and edge < -0.3
    assert 0.05 < report["dispersion"] < 0.6
    assert report["training_windows"] == 112


def test_estimate_stays_within_budget_at_20k_rows():
    rows = make_rows(per_slot=5000)
    # CPU time, not wall time: the 900 ms budget is about how much work the
    # estimator does, and a shared runner may deschedule this process at will.
    started = time.process_time()
    coeff, report = learn(rows)
    boosted = placement_jobs.rising_slots(rows)
    elapsed = time.process_time() - started
    assert report["training_windows"] == 20000
    assert elapsed < 0.9, f"estimation burned {elapsed * 1000:.0f} ms of CPU for 20k readings"
    assert boosted == set()


def test_predict_scales_with_exposure():
    coeff, _ = learn(make_rows())
    quiet = predict(coeff, RAILS[0], NOTICE, {"estimated_visits": 100, "rainy": False})
    busy = predict(coeff, RAILS[0], NOTICE, {"estimated_visits": 400, "rainy": False})
    assert busy == pytest.approx(quiet * 4, rel=1e-3)
