"""开门前补测派单。

一次开张前测不完所有座区，所以音响员先给一个次数上限（quota）开补测清单。清单把
画像里仍需复测的座区按「离模型复测线」由近到远排好，音响员一次领走一个，领走即占
一个名额。补录参考扫频产生更新的同版画像后，未领的按新画像重排，已领的不改派。
名额用完、没有可派座区或布置改版就停派；停派后等已领的单全部交回才结单。

离线测量的读数凭领单回执交回。同一回执重试只记一次测次；读数按清单所属版次落库，
所以换布置后才交回的读数归旧单，不会进入新场画像。
"""

import uuid

from psycopg.errors import UniqueViolation

from core.errors import DomainError
from domain.rooms import overview

LIST_FIELDS = (
    "id, room_code, revision, profile_id, quota, opened_by, opened_at, "
    "halt_cause, halted_at, settled_at"
)
ORDER_FIELDS = (
    "id, list_id, zone, margin, rank, status, claimed_by, claimed_at, "
    "receipt_ref, reading_id, returned_at"
)


def _candidates(report: dict) -> list[dict]:
    """画像里仍判复测的座区，按离复测线（residual_limit）的距离由近到远。"""
    limit = float(report["residual_limit"])
    ranked = []
    for entry in report["zones"]:
        if entry["disposition"] != "retest":
            continue
        residual = float(entry["reconstruction_error"])
        ranked.append({
            "zone": entry["zone"],
            "margin": residual - limit,
            "distance": abs(residual - limit),
        })
    ranked.sort(key=lambda item: (item["distance"], item["zone"]))
    return ranked


def _profile(conn, room, profile_id):
    row = conn.execute(
        "SELECT * FROM loop_profiles WHERE id=%s AND room_code=%s", (profile_id, room)
    ).fetchone()
    if row is None:
        raise DomainError(404, "Loop profile does not exist")
    return row


def _list_row(conn, room, list_id, *, lock=False):
    query = f"SELECT {LIST_FIELDS} FROM retest_lists WHERE id=%s AND room_code=%s"
    if lock:
        query += " FOR UPDATE"
    row = conn.execute(query, (list_id, room)).fetchone()
    if row is None:
        raise DomainError(404, "Retest list not found")
    return row


def _order_counts(conn, list_id):
    return conn.execute(
        """SELECT
               count(*) FILTER (WHERE status='open')     AS open,
               count(*) FILTER (WHERE status='claimed')  AS claimed,
               count(*) FILTER (WHERE status='returned') AS returned,
               count(*) FILTER (WHERE claim_id IS NOT NULL) AS used
           FROM retest_orders WHERE list_id=%s""", (list_id,)
    ).fetchone()


def _order_rows(conn, list_id):
    return conn.execute(
        f"SELECT {ORDER_FIELDS} FROM retest_orders WHERE list_id=%s ORDER BY rank, id", (list_id,)
    ).fetchall()


def _repr(conn, list_id):
    row = conn.execute(f"SELECT {LIST_FIELDS} FROM retest_lists WHERE id=%s", (list_id,)).fetchone()
    counts = _order_counts(conn, list_id)
    profile = conn.execute(
        "SELECT last_reading FROM loop_profiles WHERE id=%s", (row["profile_id"],)
    ).fetchone()
    result = {field: row[field] for field in LIST_FIELDS.split(", ")}
    result.update({
        "profile_last_reading": profile["last_reading"] if profile else None,
        "remaining_quota": max(int(row["quota"]) - int(counts["used"]), 0),
        "open_orders": counts["open"],
        "claimed_orders": counts["claimed"],
        "returned_orders": counts["returned"],
        "dropped_orders": conn.execute(
            "SELECT count(*)::int AS n FROM retest_orders WHERE list_id=%s AND status='dropped'",
            (list_id,),
        ).fetchone()["n"],
    })
    return {"list": result, "orders": _order_rows(conn, list_id)}


def _maybe_settle(conn, list_id):
    """停派后已领的单全部交回，才结单；未领的收尾为 dropped。"""
    row = conn.execute(f"SELECT {LIST_FIELDS} FROM retest_lists WHERE id=%s", (list_id,)).fetchone()
    if row["settled_at"] is not None or row["halted_at"] is None:
        return False
    pending = conn.execute(
        "SELECT count(*)::int AS n FROM retest_orders WHERE list_id=%s AND status='claimed'",
        (list_id,),
    ).fetchone()["n"]
    if pending:
        return False
    conn.execute("UPDATE retest_orders SET status='dropped' WHERE list_id=%s AND status='open'",
                 (list_id,))
    conn.execute(
        "UPDATE retest_lists SET settled_at=now() WHERE id=%s AND settled_at IS NULL", (list_id,)
    )
    return True


def _halt(conn, list_id, cause):
    row = conn.execute(f"SELECT {LIST_FIELDS} FROM retest_lists WHERE id=%s", (list_id,)).fetchone()
    if row["halted_at"] is None:
        conn.execute(
            "UPDATE retest_lists SET halt_cause=%s, halted_at=now() WHERE id=%s", (cause, list_id)
        )
    _maybe_settle(conn, list_id)


def _rerank(conn, row):
    """补录扫频产生更新的同版画像后，只重排未领的座区。"""
    current = conn.execute(
        "SELECT last_reading FROM loop_profiles WHERE id=%s", (row["profile_id"],)
    ).fetchone()
    latest = conn.execute(
        """SELECT id, last_reading, report FROM loop_profiles
           WHERE room_code=%s AND revision=%s
           ORDER BY last_reading DESC, id DESC LIMIT 1""",
        (row["room_code"], row["revision"]),
    ).fetchone()
    if current is None or latest is None:
        return False
    if latest["last_reading"] <= current["last_reading"] or latest["id"] == row["profile_id"]:
        return False

    candidates = _candidates(latest["report"])
    wanted = {item["zone"] for item in candidates}
    existing = {
        item["zone"]: item for item in conn.execute(
            "SELECT id, zone, status, rank FROM retest_orders WHERE list_id=%s", (row["id"],)
        ).fetchall()
    }
    # 新画像里已可分配的座区不再补测；未领的撤掉，已领的留着等交回。
    for zone, item in existing.items():
        if item["status"] == "open" and zone not in wanted:
            conn.execute("DELETE FROM retest_orders WHERE id=%s", (item["id"],))

    # 已领的单保留原名次；未领的接在其后按新画像重排。
    rank = max((item["rank"] for item in existing.values()
                if item["status"] in {"claimed", "returned"}), default=0)
    for item in candidates:
        found = existing.get(item["zone"])
        if found is not None and found["status"] in {"claimed", "returned"}:
            continue  # 已领的不改派、不重排
        rank += 1
        if found is None:
            conn.execute(
                """INSERT INTO retest_orders(list_id, room_code, zone, margin, rank)
                   VALUES (%s,%s,%s,%s,%s)""",
                (row["id"], row["room_code"], item["zone"], item["margin"], rank),
            )
        else:
            conn.execute(
                "UPDATE retest_orders SET margin=%s, rank=%s WHERE id=%s",
                (item["margin"], rank, found["id"]),
            )
    conn.execute("UPDATE retest_lists SET profile_id=%s WHERE id=%s", (latest["id"], row["id"]))
    return True


def _reconcile(conn, room, row):
    """把清单对齐到当前布置与最新画像。必须持有清单行锁。"""
    if row["settled_at"] is not None:
        return
    if overview(conn, room)["active_revision"] != row["revision"]:
        _halt(conn, row["id"], "revision")
        return
    if row["halted_at"] is not None:
        return
    _rerank(conn, row)
    if _order_counts(conn, row["id"])["open"] == 0:
        _halt(conn, row["id"], "exhausted")


def open_list(conn, room, profile_id, quota, opened_by):
    active = overview(conn, room, lock=True)["active_revision"]
    profile = _profile(conn, room, profile_id)
    if profile["revision"] != active:
        raise DomainError(409, "Profile references an obsolete layout")
    # 补测清单必须基于当前布置上最新的画像，否则排序用的仍是旧读数。
    latest = conn.execute(
        "SELECT max(last_reading) AS latest FROM loop_profiles WHERE room_code=%s AND revision=%s",
        (room, active),
    ).fetchone()["latest"]
    if latest != profile["last_reading"]:
        raise DomainError(409, "Remeasure coverage and recalculate before opening a retest list")
    if conn.execute(
        "SELECT 1 FROM retest_lists WHERE room_code=%s AND revision=%s AND settled_at IS NULL",
        (room, active),
    ).fetchone():
        raise DomainError(409, "A retest list is already open for this layout")
    row = conn.execute(
        """INSERT INTO retest_lists(room_code, revision, profile_id, quota, opened_by)
           VALUES (%s,%s,%s,%s,%s) RETURNING """ + LIST_FIELDS,
        (room, active, profile_id, quota, opened_by),
    ).fetchone()
    for position, item in enumerate(_candidates(profile["report"]), start=1):
        conn.execute(
            """INSERT INTO retest_orders(list_id, room_code, zone, margin, rank)
               VALUES (%s,%s,%s,%s,%s)""",
            (row["id"], room, item["zone"], item["margin"], position),
        )
    counts = _order_counts(conn, row["id"])
    if counts["open"] == 0:
        _halt(conn, row["id"], "exhausted")
    return _repr(conn, row["id"])


def detail(conn, room, list_id):
    row = _list_row(conn, room, list_id, lock=True)
    _reconcile(conn, room, row)
    return _repr(conn, row["id"])


def _claimed_orders(conn, claim_id):
    return conn.execute(
        f"SELECT {ORDER_FIELDS} FROM retest_orders WHERE claim_id=%s ORDER BY rank, id",
        (claim_id,),
    ).fetchall()


def _replay(conn, list_id, claim_id):
    result = _repr(conn, list_id)
    result["orders"] = _claimed_orders(conn, claim_id)
    result["replayed"] = True
    return result


def claim(conn, room, list_id, operator, claim_ref=None):
    auditorium = overview(conn, room, lock=True)
    row = _list_row(conn, room, list_id, lock=True)

    # 回执丢了重试：同一个领单请求号直接还回原单，不再占名额。
    if claim_ref is not None:
        replay = conn.execute(
            "SELECT id FROM retest_claims WHERE list_id=%s AND claim_ref=%s",
            (list_id, claim_ref),
        ).fetchone()
        if replay is not None:
            return _replay(conn, list_id, replay["id"])

    if row["settled_at"] is not None:
        raise DomainError(409, "Retest list is settled")
    if row["halted_at"] is not None:
        raise DomainError(409, f"Dispatch halted: {row['halt_cause']}")
    if auditorium["active_revision"] != row["revision"]:
        _halt(conn, list_id, "revision")
        raise DomainError(409, "Furniture layout has changed; dispatch halted")
    _rerank(conn, row)

    counts = _order_counts(conn, list_id)
    if counts["used"] >= row["quota"]:
        _halt(conn, list_id, "quota")
        raise DomainError(409, "Retest quota is exhausted")
    order = conn.execute(
        """SELECT id, zone FROM retest_orders
           WHERE list_id=%s AND status='open' ORDER BY rank, id LIMIT 1""", (list_id,)
    ).fetchone()
    if order is None:
        _halt(conn, list_id, "exhausted")
        raise DomainError(409, "No seat zone is waiting for retest")

    claim_ref = claim_ref or uuid.uuid4().hex
    try:
        with conn.transaction():
            created = conn.execute(
                "INSERT INTO retest_claims(list_id, claim_ref, operator) VALUES (%s,%s,%s) "
                "RETURNING id", (list_id, claim_ref, operator),
            ).fetchone()
    except UniqueViolation:
        # 同一请求号并发到达：还回先到的那一单。
        replay = conn.execute(
            "SELECT id FROM retest_claims WHERE list_id=%s AND claim_ref=%s", (list_id, claim_ref)
        ).fetchone()
        return _replay(conn, list_id, replay["id"])

    receipt = uuid.uuid4().hex
    conn.execute(
        """UPDATE retest_orders
           SET status='claimed', claim_id=%s, claimed_by=%s, claimed_at=now(), receipt_ref=%s
           WHERE id=%s""",
        (created["id"], operator, receipt, order["id"]),
    )

    used = counts["used"] + 1
    if used >= row["quota"]:
        _halt(conn, list_id, "quota")
    elif _order_counts(conn, list_id)["open"] == 0:
        _halt(conn, list_id, "exhausted")

    result = _repr(conn, list_id)
    result["orders"] = _claimed_orders(conn, created["id"])
    result["replayed"] = False
    return result


RETURN_FIELDS = ("meter_ref", "kind", "hz100", "hz500", "hz1000", "hz5000", "noise")


def record_return(conn, room, list_id, receipt_ref, reading):
    row = _list_row(conn, room, list_id, lock=True)
    _reconcile(conn, room, row)
    order = conn.execute(
        f"SELECT {ORDER_FIELDS} FROM retest_orders WHERE list_id=%s AND receipt_ref=%s",
        (list_id, receipt_ref),
    ).fetchone()
    if order is None:
        raise DomainError(404, "Retest receipt not found")
    if order["status"] == "returned":
        # 回执重试：原样还回，不重复记测次。
        return _return_result(conn, list_id, order, replayed=True)
    if order["status"] != "claimed":
        raise DomainError(409, "Retest order is not in the claimed state")
    if reading.get("zone") not in (None, order["zone"]):
        raise DomainError(409, "Reading does not match the dispatched seat zone")
    if reading.get("kind") != "spot":
        raise DomainError(409, "Retest returns carry a seat-zone spot measurement")

    params = {key: reading[key] for key in RETURN_FIELDS}
    # 版次与座区以清单为准：离线期间换了布置，读数也只归旧单。
    params.update(room=row["room_code"], revision=row["revision"], zone=order["zone"])
    reading_id = conn.execute(
        """INSERT INTO loop_readings
               (room_code, revision, zone, meter_ref, kind, hz100, hz500, hz1000, hz5000, noise)
           VALUES (%(room)s,%(revision)s,%(zone)s,%(meter_ref)s,%(kind)s,
                   %(hz100)s,%(hz500)s,%(hz1000)s,%(hz5000)s,%(noise)s)
           RETURNING id""",
        params,
    ).fetchone()["id"]
    conn.execute(
        """UPDATE retest_orders
           SET status='returned', reading_id=%s, returned_at=now() WHERE id=%s""",
        (reading_id, order["id"]),
    )
    order = conn.execute(
        f"SELECT {ORDER_FIELDS} FROM retest_orders WHERE id=%s", (order["id"],)
    ).fetchone()
    _maybe_settle(conn, list_id)
    return _return_result(conn, list_id, order, replayed=False)


def _return_result(conn, list_id, order, *, replayed):
    reading = None
    if order["reading_id"] is not None:
        reading = conn.execute(
            "SELECT id, revision, zone, meter_ref, kind, hz100, hz500, hz1000, hz5000, noise "
            "FROM loop_readings WHERE id=%s", (order["reading_id"],)
        ).fetchone()
    result = _repr(conn, list_id)
    result["order"] = order
    result["reading"] = reading
    result["replayed"] = replayed
    return result


def return_detail(conn, room, list_id, receipt_ref):
    """回执丢了重试时先查一下：已经记过测次就原样还回，不重复落库。"""
    _list_row(conn, room, list_id, lock=True)
    order = conn.execute(
        f"SELECT {ORDER_FIELDS} FROM retest_orders WHERE list_id=%s AND receipt_ref=%s",
        (list_id, receipt_ref),
    ).fetchone()
    if order is None:
        raise DomainError(404, "Retest receipt not found")
    return _return_result(conn, list_id, order, replayed=False)
