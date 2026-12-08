CREATE TABLE flip_histories (
    source_ref text PRIMARY KEY,
    board text NOT NULL REFERENCES street_boards(code),
    slot text NOT NULL REFERENCES magnetic_slots(code),
    category text NOT NULL CHECK(category IN ('activity','service','emergency')),
    visits integer NOT NULL CHECK(visits BETWEEN 1 AND 100000),
    flips integer NOT NULL CHECK(flips BETWEEN 0 AND visits),
    rainy boolean NOT NULL
);
CREATE TABLE placement_plans (
    code text PRIMARY KEY,
    notice text NOT NULL REFERENCES permit_notices(code),
    starts_at timestamptz NOT NULL,
    ends_at timestamptz NOT NULL CHECK(ends_at>starts_at),
    estimated_visits integer NOT NULL CHECK(estimated_visits BETWEEN 1 AND 100000),
    rainy boolean NOT NULL,
    requested_by text NOT NULL REFERENCES users(username)
);
