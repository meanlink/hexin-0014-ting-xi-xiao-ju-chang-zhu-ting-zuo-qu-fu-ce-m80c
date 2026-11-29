from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.entitlements import approved_zones
from domain.readings import maximum_id
from domain.rooms import overview


def release(conn, room, profile_id, programme, zones, reviewer):
    revision, seats = approved_zones(conn, room, profile_id, zones)
    return conn.execute(
        """INSERT INTO seat_releases(room_code,revision,profile_id,reviewer,programme,zones)
           VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
        (room, revision, profile_id, reviewer, programme, Jsonb(seats)),
    ).fetchone()


def find_release(conn, room, release_id):
    row = conn.execute(
        """SELECT seat_releases.*, loop_profiles.last_reading FROM seat_releases
           JOIN loop_profiles ON seat_releases.profile_id=loop_profiles.id
           WHERE seat_releases.id=%s AND seat_releases.room_code=%s""", (release_id, room)
    ).fetchone()
    if row is None:
        raise DomainError(404, "Allocation release not found")
    current = overview(conn, room)["active_revision"]
    row["current"] = (
        row["revision"] == current and maximum_id(conn, room, current) == row["last_reading"]
    )
    return row


def allocation(conn, room, release_id):
    row = find_release(conn, room, release_id)
    if not row["current"]:
        raise DomainError(409, "Seat eligibility has expired for this layout")
    return {"release_id": release_id, "programme": row["programme"], "zones": row["zones"],
            "eligible_seats": sum(zone["seats"] for zone in row["zones"])}
