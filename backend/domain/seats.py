from domain.rooms import overview


def register_zone(conn, room, zone, seats):
    overview(conn, room, lock=True)
    return conn.execute(
        "INSERT INTO seating_zones VALUES (%s,%s,%s) RETURNING *", (room, zone, seats)
    ).fetchone()


def zone_inventory(conn, room):
    return conn.execute(
        "SELECT zone, seats FROM seating_zones WHERE room_code=%s ORDER BY zone", (room,)
    ).fetchall()
