import uuid
from datetime import time
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel

Weekday = Annotated[int, Field(ge=0, le=6, description="0 = Monday ... 6 = Sunday")]
SlotMinutes = Annotated[int, Field(ge=5, le=480)]
Capacity = Annotated[int, Field(ge=1, le=1000)]


class SlotRuleCreate(BaseModel):
    weekday: Weekday
    start_time: time
    end_time: time
    slot_minutes: SlotMinutes = 30
    capacity: Capacity = 1

    @model_validator(mode="after")
    def end_after_start(self) -> Self:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class SlotRuleUpdate(BaseModel):
    weekday: Weekday | None = None
    start_time: time | None = None
    end_time: time | None = None
    slot_minutes: SlotMinutes | None = None
    capacity: Capacity | None = None


class SlotRuleOut(ORMModel):
    id: uuid.UUID
    weekday: int
    start_time: time
    end_time: time
    slot_minutes: int
    capacity: int
