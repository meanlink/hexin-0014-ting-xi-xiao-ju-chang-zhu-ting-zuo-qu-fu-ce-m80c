from core.errors import DomainError


def overview(conn, room: str, *, lock: bool = False):
    query = "SELECT code, title, active_revision FROM auditoriums WHERE code=%s"
    if lock:
        query += " FOR UPDATE"
    row = conn.execute(query, (room,)).fetchone()
    if row is None:
        raise DomainError(404, "Auditorium does not exist")
    return row


def register(conn, room, title, note):
    conn.execute("INSERT INTO auditoriums(code,title) VALUES (%s,%s)", (room, title))
    conn.execute(
        "INSERT INTO layouts(room_code,revision,furniture_note) VALUES (%s,1,%s)", (room, note)
    )
    return overview(conn, room)
