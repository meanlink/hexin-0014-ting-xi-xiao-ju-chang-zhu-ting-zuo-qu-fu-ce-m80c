from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.access import allow
from core.db import transaction
from domain.release_book import allocation, find_release, release

router = APIRouter(prefix="/auditoriums", tags=["现场座席分配"])


class SeatRelease(BaseModel):
    profile_id: int = Field(ge=1)
    programme: str = Field(min_length=2, max_length=100)
    zones: list[str] = Field(min_length=1, max_length=50)


@router.post("/{room}/releases")
def sign(room: str, body: SeatRelease, reviewer=Depends(allow("admin"))):
    with transaction() as conn:
        return release(conn, room, body.profile_id, body.programme, body.zones, reviewer["id"])


@router.get("/{room}/releases/{release_id}")
def detail(room: str, release_id: int, _member=Depends(allow())):
    with transaction() as conn:
        return find_release(conn, room, release_id)


@router.get("/{room}/releases/{release_id}/allocation")
def consume(room: str, release_id: int, _member=Depends(allow())):
    with transaction() as conn:
        return allocation(conn, room, release_id)
