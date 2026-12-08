CREATE TABLE posted_tiles (
    plan text PRIMARY KEY REFERENCES placement_plans(code),
    notice text NOT NULL UNIQUE REFERENCES permit_notices(code),
    slot text NOT NULL REFERENCES magnetic_slots(code),
    model_job bigint NOT NULL REFERENCES jobs(id),
    mounting_ref text NOT NULL UNIQUE,
    signed_by text NOT NULL REFERENCES users(username)
);
CREATE INDEX placements_by_slot ON posted_tiles(slot);
CREATE TABLE tile_returns (
    plan text PRIMARY KEY REFERENCES posted_tiles(plan),
    removal_ref text NOT NULL UNIQUE,
    retrieved_at timestamptz NOT NULL,
    visits integer NOT NULL CHECK(visits >= 1),
    flips integer NOT NULL CHECK(flips BETWEEN 0 AND visits),
    tile_intact boolean NOT NULL,
    late boolean NOT NULL,
    recorded_by text NOT NULL REFERENCES users(username)
);
