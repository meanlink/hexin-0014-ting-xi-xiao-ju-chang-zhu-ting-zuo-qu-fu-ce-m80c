-- 开门前补测派单：按画像复测线从近到远排座区，音响员领单，离线上报后归单。
--
-- 一个布置版次只保留一张未结的补测清单。清单以某个画像为基准；补录参考扫频产生
-- 更新的同版画像后，未领的派单按新画像重排，已领的不再改派。

CREATE TABLE retest_lists (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_code text NOT NULL,
    revision integer NOT NULL,
    -- 当前排序所依据的画像；补录重排后改为更新的同版画像。
    profile_id bigint NOT NULL REFERENCES loop_profiles(id),
    -- 音响员填的次数上限：每领走一个座区占一个名额。
    quota integer NOT NULL CHECK (quota > 0),
    opened_by bigint NOT NULL REFERENCES users(id),
    opened_at timestamptz NOT NULL DEFAULT now(),
    -- quota：名额用完；exhausted：没有可派的座区；revision：布置已改版。
    halt_cause text CHECK (halt_cause IN ('quota', 'exhausted', 'revision')),
    halted_at timestamptz,
    -- 停派后所有已领的单交回，才结单。
    settled_at timestamptz,
    FOREIGN KEY (room_code, revision) REFERENCES layouts(room_code, revision),
    CHECK ((halt_cause IS NULL) = (halted_at IS NULL)),
    CHECK (settled_at IS NULL OR halted_at IS NOT NULL)
);
-- 同一布置版次同时只能有一张未结的补测清单。
CREATE UNIQUE INDEX retest_lists_unsettled ON retest_lists(room_code, revision)
    WHERE settled_at IS NULL;

-- 一次领单提交一行。claim_ref 是客户端幂等键：同一请求重试不再占名额。
CREATE TABLE retest_claims (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    list_id bigint NOT NULL REFERENCES retest_lists(id),
    claim_ref text NOT NULL,
    operator bigint NOT NULL REFERENCES users(id),
    claimed_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(list_id, claim_ref)
);

CREATE TABLE retest_orders (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    list_id bigint NOT NULL REFERENCES retest_lists(id),
    claim_id bigint REFERENCES retest_claims(id),
    room_code text NOT NULL,
    zone text NOT NULL,
    -- 画像重建误差减去复测线。需要复测的座区里，这个值越小离复测线越近。
    margin real NOT NULL,
    rank integer NOT NULL CHECK (rank > 0),
    -- dropped：结单时仍未领走的座区，清单收尾不再派。
    status text NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'claimed', 'returned', 'dropped')),
    claimed_by bigint REFERENCES users(id),
    claimed_at timestamptz,
    -- 领单回执号；客户端凭它交回离线读数。
    receipt_ref text UNIQUE,
    reading_id bigint REFERENCES loop_readings(id),
    returned_at timestamptz,
    FOREIGN KEY (room_code, zone) REFERENCES seating_zones(room_code, zone),
    UNIQUE(list_id, zone),
    CHECK (
        (status IN ('open', 'dropped') AND claim_id IS NULL AND claimed_by IS NULL
         AND claimed_at IS NULL AND receipt_ref IS NULL AND reading_id IS NULL)
        OR (status = 'claimed' AND claim_id IS NOT NULL AND claimed_by IS NOT NULL
            AND claimed_at IS NOT NULL AND receipt_ref IS NOT NULL AND reading_id IS NULL)
        OR (status = 'returned' AND claim_id IS NOT NULL AND claimed_by IS NOT NULL
            AND claimed_at IS NOT NULL AND receipt_ref IS NOT NULL
            AND reading_id IS NOT NULL AND returned_at IS NOT NULL)
    )
);
CREATE INDEX retest_orders_queue ON retest_orders(list_id, status, rank, id);
