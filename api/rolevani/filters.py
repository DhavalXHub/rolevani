"""The search filters: one strict schema shared by the parser, the API and the database query."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .classify import topics
from .places import city_index, city_label, state_index

MAX_PAY = 10_000_000
Sort = Literal["newest", "oldest", "match", "pay", "nearest"]


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["internship", "job"] | None = None
    level: Literal["fresher", "experienced"] | None = None
    topic: str | None = None
    words: str = Field("", max_length=120)
    skills: list[str] = Field(default_factory=list, max_length=8)
    paid: bool = False
    min_pay: int | None = Field(None, ge=0, le=MAX_PAY)
    city: str | None = None
    state: str | None = None
    km: int = Field(50, ge=5, le=500)
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    workplace: Literal["remote", "hybrid", "office"] | None = None
    # "Ahmedabad or remote": remote openings count as well as those near the place.
    or_remote: bool = False
    max_months: int | None = Field(None, ge=1, le=24)
    start_month: str | None = Field(None, pattern=r"^20[2-3]\d-(0[1-9]|1[0-2])$")
    graduation_year: int | None = Field(None, ge=2020, le=2039)
    posted_within_days: int | None = Field(None, ge=1, le=365)
    sort: Sort = "newest"

    @field_validator("topic")
    @classmethod
    def known_topic(cls, value):
        if value is not None and value not in topics():
            raise ValueError("unknown topic")
        return value

    @field_validator("city")
    @classmethod
    def known_city(cls, value):
        if value is None:
            return None
        city = city_index().get(value.strip().lower())
        if city is None:
            raise ValueError("unknown city")
        return city_label(city)

    @field_validator("state")
    @classmethod
    def known_state(cls, value):
        if value is None:
            return None
        if value.strip().lower() not in state_index():
            raise ValueError("unknown state")
        return state_index()[value.strip().lower()]

    @field_validator("skills")
    @classmethod
    def short_skills(cls, value):
        if any(not 1 <= len(skill) <= 40 for skill in value):
            raise ValueError("skills must be 1 to 40 characters")
        return value
