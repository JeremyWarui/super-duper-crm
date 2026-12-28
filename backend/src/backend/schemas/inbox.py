"""The inbox: what the website's question form takes, and an item as the team works it."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from backend.models.enums import DataRequestStatus, InboxKind, Topic
from backend.schemas.common import PlainLines, WriteModel, consent
from backend.schemas.website import PlainName


class QuestionCreate(WriteModel):
    """A question from the website; `contact` is a Kenyan mobile number or an email address."""

    name: PlainName
    contact: str = Field(min_length=1, max_length=254)
    question: PlainLines = Field(min_length=5, max_length=2000)
    topic: Topic | None = None
    ward: uuid.UUID | None = None
    consent_given: consent("Tick the box so the campaign can answer you.", strict=True)


class InboxRead(BaseModel):
    id: uuid.UUID
    kind: InboxKind
    name: str
    contact: str
    body: str
    topic: Topic | None
    ward_name: str
    status: DataRequestStatus
    note: str
    owner: uuid.UUID | None
    owner_name: str
    created_at: datetime


class InboxUpdate(WriteModel):
    """Only the fields sent change; an owner of null hands it back."""

    owner: uuid.UUID | None = None
    note: PlainLines = Field(default="", max_length=2000)
    status: Literal["open", "done"] = "open"
