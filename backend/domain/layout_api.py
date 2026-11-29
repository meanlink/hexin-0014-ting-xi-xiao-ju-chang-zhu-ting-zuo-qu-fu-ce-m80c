from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.access import allow
from core.db import transaction
from domain import layouts, rooms, seats

router = APIRouter(prefix="/auditoriums", tags=["布置与座区"])


class Room(BaseModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9-]{1,30}$")
    title: str = Field(min_length=2, max_length=80)
    furniture_note: str = Field(min_length=2, max_length=160)


class Furniture(BaseModel):
    expected_revision: int = Field(ge=1)
    furniture_note: str = Field(min_length=2, max_length=160)


class Zone(BaseModel):
    zone: str = Field(pattern=r"^[a-z][a-z0-9-]{1,30}$")
    seats: int = Field(ge=1, le=400)


@router.post("")
def register(body: Room, _member=Depends(allow("admin"))):
    with transaction() as conn:
        return rooms.register(conn, body.code, body.title, body.furniture_note)


@router.get("/{room}")
def get_layout(room: str, _member=Depends(allow())):
    with transaction() as conn:
        auditorium = rooms.overview(conn, room)
        revision = auditorium["active_revision"]
        return {"auditorium": auditorium, "layout": layouts.layout(conn, room, revision),
                "zones": seats.zone_inventory(conn, room)}


@router.post("/{room}/layouts")
def install(room: str, body: Furniture, _member=Depends(allow("admin"))):
    with transaction() as conn:
        return layouts.install(conn, room, body.expected_revision, body.furniture_note)


@router.post("/{room}/zones")
def add_zone(room: str, body: Zone, _member=Depends(allow("admin"))):
    with transaction() as conn:
        return seats.register_zone(conn, room, body.zone, body.seats)
