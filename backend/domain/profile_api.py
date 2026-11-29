from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.access import allow
from core.db import transaction
from core.errors import DomainError
from core.jobs import enqueue
from domain.profiles import get_profile
from domain.rooms import overview

router = APIRouter(prefix="/auditoriums", tags=["频段画像"])


class ProfileRequest(BaseModel):
    revision: int = Field(ge=1)


@router.post("/{room}/profiles")
def submit(room: str, body: ProfileRequest, _member=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        if overview(conn, room)["active_revision"] != body.revision:
            raise DomainError(409, "Profile request references an obsolete layout")
        return enqueue(conn, "loop_profile", {"room": room, "revision": body.revision})


@router.get("/{room}/profiles/{profile_id}")
def detail(room: str, profile_id: int, _member=Depends(allow())):
    with transaction() as conn:
        return get_profile(conn, room, profile_id)
