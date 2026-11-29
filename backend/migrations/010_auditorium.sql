CREATE TABLE auditoriums (
    code text PRIMARY KEY,
    title text NOT NULL,
    active_revision integer NOT NULL DEFAULT 1 CHECK (active_revision > 0)
);
CREATE TABLE layouts (
    room_code text NOT NULL REFERENCES auditoriums(code),
    revision integer NOT NULL CHECK (revision > 0),
    furniture_note text NOT NULL,
    PRIMARY KEY(room_code, revision)
);
CREATE TABLE seating_zones (
    room_code text NOT NULL REFERENCES auditoriums(code),
    zone text NOT NULL,
    seats integer NOT NULL CHECK (seats > 0),
    PRIMARY KEY(room_code, zone)
);
