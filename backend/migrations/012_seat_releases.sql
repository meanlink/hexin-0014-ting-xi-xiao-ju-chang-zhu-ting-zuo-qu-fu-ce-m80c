CREATE TABLE loop_profiles (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_code text NOT NULL,
    revision integer NOT NULL,
    last_reading bigint NOT NULL REFERENCES loop_readings(id),
    report jsonb NOT NULL,
    FOREIGN KEY (room_code, revision) REFERENCES layouts(room_code, revision),
    UNIQUE(room_code, revision, last_reading)
);
CREATE TABLE seat_releases (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_code text NOT NULL,
    revision integer NOT NULL,
    profile_id bigint NOT NULL REFERENCES loop_profiles(id),
    reviewer bigint NOT NULL REFERENCES users(id),
    programme text NOT NULL,
    zones jsonb NOT NULL,
    released_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (room_code, revision) REFERENCES layouts(room_code, revision),
    UNIQUE(room_code, revision, programme, profile_id)
);
