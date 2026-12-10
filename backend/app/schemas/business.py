import uuid
from datetime import datetime, time
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.models import BusinessType, Dialect
from app.schemas.common import ORMModel

Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Keyword = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Timezone = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z_]+(/[A-Za-z0-9_+\-]+)*$", max_length=64)
]


class OpenRange(BaseModel):
    open: time
    close: time

    @model_validator(mode="after")
    def close_after_open(self) -> Self:
        if self.close <= self.open:
            raise ValueError("close must be after open")
        return self


Hours = dict[Weekday, list[OpenRange]]


class BusinessCreate(BaseModel):
    name: Name
    type: BusinessType
    dialect: Dialect = Dialect.eg
    tone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = "friendly"
    timezone: Timezone = "Africa/Cairo"
    hours: Hours = Field(default_factory=dict)
    handoff_keywords: list[Keyword] = Field(default_factory=list, max_length=50)


class BusinessUpdate(BaseModel):
    name: Name | None = None
    type: BusinessType | None = None
    dialect: Dialect | None = None
    tone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    timezone: Timezone | None = None
    hours: Hours | None = None
    handoff_keywords: list[Keyword] | None = Field(default=None, max_length=50)


class BusinessOut(ORMModel):
    id: uuid.UUID
    name: str
    type: BusinessType
    dialect: Dialect
    tone: str
    timezone: str
    hours: Hours
    handoff_keywords: list[str]
    created_at: datetime
