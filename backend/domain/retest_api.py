from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.access import allow
from core.db import transaction
from domain.reading_input import LoopReading
from domain import retest

router = APIRouter(prefix="/auditoriums", tags=["开门前补测派单"])


class OpenList(BaseModel):
    profile_id: int = Field(ge=1)
    quota: int = Field(ge=1, le=200)


class Claim(BaseModel):
    # 可选：客户端给同一个领单请求带固定请求号，重试时还回原来那一单。
    claim_ref: str | None = Field(default=None, min_length=8, max_length=64)


class Return(BaseModel):
    receipt_ref: str = Field(min_length=8, max_length=64)
    reading: LoopReading


@router.post("/{room}/retest-lists")
def open_list(room: str, body: OpenList, member=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return retest.open_list(conn, room, body.profile_id, body.quota, member["id"])


@router.get("/{room}/retest-lists/{list_id}")
def list_detail(room: str, list_id: int, _member=Depends(allow())):
    with transaction() as conn:
        return retest.detail(conn, room, list_id)


@router.post("/{room}/retest-lists/{list_id}/claims")
def claim(room: str, list_id: int, body: Claim | None = None,
          member=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return retest.claim(conn, room, list_id, member["id"],
                            body.claim_ref if body else None)


@router.post("/{room}/retest-lists/{list_id}/returns")
def record_return(room: str, list_id: int, body: Return,
                  member=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return retest.record_return(conn, room, list_id, body.receipt_ref,
                                    body.reading.model_dump())


@router.get("/{room}/retest-lists/{list_id}/returns/{receipt_ref}")
def return_detail(room: str, list_id: int, receipt_ref: str, _member=Depends(allow())):
    with transaction() as conn:
        return retest.return_detail(conn, room, list_id, receipt_ref)
