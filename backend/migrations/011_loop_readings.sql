CREATE TABLE loop_readings (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_code text NOT NULL,
    revision integer NOT NULL,
    zone text NOT NULL,
    meter_ref text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('reference','spot')),
    hz100 real NOT NULL CHECK (hz100 BETWEEN -50 AND 15),
    hz500 real NOT NULL CHECK (hz500 BETWEEN -50 AND 15),
    hz1000 real NOT NULL CHECK (hz1000 BETWEEN -50 AND 15),
    hz5000 real NOT NULL CHECK (hz5000 BETWEEN -50 AND 15),
    noise real NOT NULL CHECK (noise BETWEEN -70 AND 0),
    FOREIGN KEY (room_code, revision) REFERENCES layouts(room_code, revision),
    FOREIGN KEY (room_code, zone) REFERENCES seating_zones(room_code, zone),
    UNIQUE(room_code, revision, zone, kind, meter_ref)
);
CREATE INDEX loop_layout_kind ON loop_readings(room_code, revision, kind, id);
