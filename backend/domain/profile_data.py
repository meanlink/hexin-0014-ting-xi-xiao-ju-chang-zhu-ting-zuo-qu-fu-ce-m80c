from core.errors import DomainError

BANDS = ("hz100", "hz500", "hz1000", "hz5000")


def assemble(conn, room, revision):
    records = conn.execute(
        """SELECT id, zone, kind, hz100, hz500, hz1000, hz5000, noise
           FROM loop_readings WHERE room_code=%s AND revision=%s ORDER BY id""", (room, revision)
    ).fetchall()
    references = [row for row in records if row["kind"] == "reference"]
    if len(references) < 8:
        raise DomainError(409, "At least eight reference sweeps are required on the active layout")
    if len({tuple(row[band] for band in BANDS) for row in references}) < 4:
        raise DomainError(409, "Reference sweeps lack variation")
    spots = {row["zone"]: row for row in records if row["kind"] == "spot"}
    if not spots:
        raise DomainError(409, "No seat zone has a spot measurement on the active layout")
    return references, spots, records[-1]["id"]
