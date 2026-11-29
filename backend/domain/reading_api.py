from fastapi import APIRouter, Depends, Query

from core.access import allow
from core.db import transaction
from domain.reading_input import LoopReading
from domain.readings import list_readings, record
from domain.rooms import overview

router = APIRouter(prefix="/auditoriums", tags=["环路实测"])


@router.post("/{room}/readings")
def add_reading(room: str, body: LoopReading, _member=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return record(conn, room, body)


@router.get("/{room}/readings")
def current_readings(room: str, limit: int = Query(20, ge=1, le=100), _member=Depends(allow())):
    with transaction() as conn:
        revision = overview(conn, room)["active_revision"]
        return {"revision": revision, "readings": list_readings(conn, room, revision, limit)}
