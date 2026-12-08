"""Seed the Wenyuan board with synthetic overdispersed flip observations."""
import math
from random import Random

SLOTS = ("RAIL-EYE", "RAIL-MID", "RAIL-EDGE", "RAIL-911")
BASE_RATE = (19.0, 10.0, 4.6, 19.0)


def sample_poisson(rng, average):
    limit = math.exp(-average)
    roll = rng.random()
    count = 0
    while roll > limit:
        roll *= rng.random()
        count += 1
    return count


def seed(conn):
    conn.execute(
        "INSERT INTO street_boards(code,location) VALUES ('WY-STREET','文苑街角公告栏') ON CONFLICT(code) DO NOTHING",
    )
    conn.execute(
        """
        INSERT INTO magnetic_slots(code,board,visibility,clear_width_mm,emergency_only) VALUES
           ('RAIL-EYE','WY-STREET','eye',280,false), ('RAIL-MID','WY-STREET','middle',300,false),
           ('RAIL-EDGE','WY-STREET','edge',170,false), ('RAIL-911','WY-STREET','eye',310,true)
        ON CONFLICT(code) DO NOTHING
        """
    )
    conn.execute(
        """
        INSERT INTO permit_notices(code,board,permit_ref,category,tile_width_mm,priority_rank,valid_from,valid_until)
        VALUES ('NOTE-A11','WY-STREET','WY-PERMIT-11','service',150,1,'2026-11-28T08:00:00+08:00','2026-11-28T15:00:00+08:00'),
               ('NOTE-A12','WY-STREET','WY-PERMIT-12','activity',200,2,'2026-11-28T08:00:00+08:00','2026-11-28T16:00:00+08:00'),
               ('NOTE-URG','WY-STREET','WY-PERMIT-81','emergency',210,99,'2026-11-28T08:00:00+08:00','2026-11-28T13:00:00+08:00')
        ON CONFLICT(code) DO NOTHING
        """
    )
    rng = Random(56201)
    examples = []
    for slot_index, slot in enumerate(SLOTS):
        for run in range(28):
            category = "emergency" if slot == "RAIL-911" else ("activity" if run % 2 else "service")
            rainy = run % 4 == 0
            visits = 90 + (run * 13 + slot_index * 7) % 130
            avg = BASE_RATE[slot_index] * (visits / 100) * (.82 if rainy else 1)
            dispersion = .17
            noisy = rng.gammavariate(1 / dispersion, avg * dispersion)
            flips = min(visits, sample_poisson(rng, noisy))
            examples.append((f"FLIP-{slot_index + 1}-{run:02}", slot, category, visits, flips, rainy))
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO flip_histories(source_ref,board,slot,category,visits,flips,rainy)
            VALUES (%s,'WY-STREET',%s,%s,%s,%s,%s) ON CONFLICT(source_ref) DO NOTHING
            """, examples,
        )
