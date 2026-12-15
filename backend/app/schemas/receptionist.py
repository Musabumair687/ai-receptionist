from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, NotRequired, TypedDict
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReceptionistIntent(StrEnum):
    GREETING = "greeting"
    SERVICE = "service"
    PRICE = "price"
    POLICY = "policy"
    PREPARATION = "preparation"
    BOOKING = "booking"
    PROMOTION = "promotion"
    COMPLAINT = "complaint"
    HUMAN = "human"
    CLINICAL = "clinical"
    UNKNOWN = "unknown"


class IncomingTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    request_id: UUID
    message: str = Field(min_length=1, max_length=4000, pattern=r"^[^\x00]*$")


class ReceptionistRequest(IncomingTurn):
    conversation_id: UUID


class ReceptionistSource(BaseModel):
    source_id: str
    chunk_id: str


class ReceptionistResponse(BaseModel):
    message: str = Field(min_length=1)
    intent: ReceptionistIntent
    requires_human: bool
    sources: list[ReceptionistSource] = Field(default_factory=list)


@dataclass(frozen=True)
class TranscriptTurn:
    author_kind: Literal["contact", "staff", "assistant"]
    content: str


class ReceptionistState(TypedDict):
    # The application resolves clinic ownership before invoking the graph.
    clinic_id: UUID
    request: ReceptionistRequest
    history: tuple[TranscriptTurn, ...]
    intent: NotRequired[ReceptionistIntent]
    response: NotRequired[ReceptionistResponse]
