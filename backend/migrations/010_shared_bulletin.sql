CREATE TABLE street_boards (
    code text PRIMARY KEY,
    location text NOT NULL
);
CREATE TABLE magnetic_slots (
    code text PRIMARY KEY,
    board text NOT NULL REFERENCES street_boards(code),
    visibility text NOT NULL CHECK(visibility IN ('eye','middle','edge')),
    clear_width_mm integer NOT NULL CHECK(clear_width_mm BETWEEN 80 AND 700),
    emergency_only boolean NOT NULL
);
CREATE TABLE permit_notices (
    code text PRIMARY KEY,
    board text NOT NULL REFERENCES street_boards(code),
    permit_ref text NOT NULL UNIQUE,
    category text NOT NULL CHECK(category IN ('activity','service','emergency')),
    tile_width_mm integer NOT NULL CHECK(tile_width_mm BETWEEN 40 AND 700),
    priority_rank integer NOT NULL CHECK(priority_rank>0),
    valid_from timestamptz NOT NULL,
    valid_until timestamptz NOT NULL CHECK(valid_until > valid_from),
    UNIQUE(board,priority_rank)
);
