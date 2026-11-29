from core.errors import DomainError
from domain.profiles import get_profile
from domain.readings import maximum_id
from domain.rooms import overview
from domain.seats import zone_inventory


def approved_zones(conn, room, profile_id, requested):
    revision = overview(conn, room, lock=True)["active_revision"]
    profile = get_profile(conn, room, profile_id)
    if revision != profile["revision"] or maximum_id(conn, room, revision) != profile["last_reading"]:
        raise DomainError(409, "Remeasure coverage and recalculate before allocation")
    good = {entry["zone"] for entry in profile["report"]["zones"] if entry["disposition"] == "assignable"}
    blocked = sorted(set(requested) - good)
    if blocked:
        raise DomainError(409, f"Zones require loop retest: {', '.join(blocked)}")
    inventory = {row["zone"]: row for row in zone_inventory(conn, room)}
    return revision, [inventory[zone] for zone in sorted(set(requested))]
