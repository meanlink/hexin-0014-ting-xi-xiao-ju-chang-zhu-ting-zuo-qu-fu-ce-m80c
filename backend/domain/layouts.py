from core.errors import DomainError
from domain.rooms import overview


def install(conn, room, expected_revision, note):
    current = overview(conn, room, lock=True)["active_revision"]
    if current != expected_revision:
        raise DomainError(409, "Furniture layout revision has already changed")
    revision = current + 1
    conn.execute("INSERT INTO layouts VALUES (%s,%s,%s)", (room, revision, note))
    conn.execute("UPDATE auditoriums SET active_revision=%s WHERE code=%s", (revision, room))
    return {"room_code": room, "revision": revision, "furniture_note": note}


def layout(conn, room, revision):
    entry = conn.execute(
        "SELECT * FROM layouts WHERE room_code=%s AND revision=%s", (room, revision)
    ).fetchone()
    if entry is None:
        raise DomainError(404, "Layout revision does not exist")
    return entry
