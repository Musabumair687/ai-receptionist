from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

OpeningTime = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]
ClosingTime = Annotated[str, StringConstraints(pattern=r"^(?:(?:[01][0-9]|2[0-3]):[0-5][0-9]|24:00)$")]


class Period(BaseModel):
    model_config = ConfigDict(extra="forbid")

    opens_at: OpeningTime
    closes_at: ClosingTime

    @model_validator(mode="after")
    def validate_order(self):
        if self.opens_at >= self.closes_at:
            raise ValueError("Opening time must precede closing time")
        return self


Day = Annotated[list[Period], Field(max_length=12)]


class BusinessHours(BaseModel):
    model_config = ConfigDict(extra="forbid")

    monday: Day = Field(default_factory=list)
    tuesday: Day = Field(default_factory=list)
    wednesday: Day = Field(default_factory=list)
    thursday: Day = Field(default_factory=list)
    friday: Day = Field(default_factory=list)
    saturday: Day = Field(default_factory=list)
    sunday: Day = Field(default_factory=list)

    @model_validator(mode="after")
    def check_periods(self):
        for day in type(self).model_fields:
            periods = getattr(self, day)
            for previous, current in zip(periods, periods[1:]):
                if previous.closes_at > current.opens_at:
                    raise ValueError(f"{day.title()} periods must be ordered and cannot overlap")
        return self


class AISettings(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    enabled: bool = False
    welcome_message: str = Field(default="Welcome. How may I help you?", min_length=1, max_length=500)
    response_language: str = Field(default="en", pattern=r"^[a-z]{2,3}(?:-[A-Z]{2})?$")
    handoff_preference: Literal["on_request", "when_needed"] = "on_request"
