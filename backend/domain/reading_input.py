from typing import Literal

from pydantic import BaseModel, Field


class LoopReading(BaseModel):
    revision: int = Field(ge=1)
    zone: str = Field(pattern=r"^[a-z][a-z0-9-]{1,30}$")
    meter_ref: str = Field(min_length=2, max_length=40)
    kind: Literal["reference", "spot"]
    hz100: float = Field(ge=-50, le=15)
    hz500: float = Field(ge=-50, le=15)
    hz1000: float = Field(ge=-50, le=15)
    hz5000: float = Field(ge=-50, le=15)
    noise: float = Field(ge=-70, le=0)
