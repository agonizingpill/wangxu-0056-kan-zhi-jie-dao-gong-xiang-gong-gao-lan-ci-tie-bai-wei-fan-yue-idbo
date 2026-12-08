"""Typed public-board permit, display-plan and counter-return evidence."""
from enum import StrEnum
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Code = Annotated[str, Field(min_length=2, max_length=55, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]+$")]


class Category(StrEnum):
    ACTIVITY = "activity"
    SERVICE = "service"
    EMERGENCY = "emergency"


class Visibility(StrEnum):
    EYE = "eye"
    MIDDLE = "middle"
    EDGE = "edge"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoticeInput(Input):
    code: Code
    board: Code
    permit_ref: Code
    category: Category
    tile_width_mm: int = Field(ge=40, le=700)
    priority_rank: int = Field(gt=0, le=100000)
    valid_from: AwareDatetime
    valid_until: AwareDatetime

    @model_validator(mode="after")
    def bounds(self):
        if self.valid_until <= self.valid_from:
            raise ValueError("Permit notice window must be ordered")
        return self


class PlanInput(Input):
    code: Code
    notice: Code
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    estimated_visits: int = Field(ge=1, le=100000)
    rainy: bool = False

    @model_validator(mode="after")
    def bounds(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("Placement start must be before its end")
        return self


class PlacementInput(Input):
    slot: Code
    model_job: int = Field(gt=0)
    mounting_ref: Code


class CounterInput(Input):
    visits: int = Field(ge=1, le=100000)
    flips: int = Field(ge=0, le=100000)

    @model_validator(mode="after")
    def valid_counts(self):
        if self.flips > self.visits:
            raise ValueError("A flip count cannot exceed eligible visits")
        return self


class ReturnInput(CounterInput):
    removal_ref: Code
    retrieved_at: AwareDatetime
    tile_intact: bool


class HistoryInput(CounterInput):
    source_ref: Code
    slot: Code
    category: Category
    rainy: bool
