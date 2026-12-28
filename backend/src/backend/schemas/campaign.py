"""Campaign, target, mobilizer, event and supporter schemas; foreign keys use the bare name."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import AliasPath, Field, ValidationInfo, field_validator

from backend.models.enums import (
    EventStatus,
    OfficeLevel,
    OperationalGrain,
    SupportLevel,
    TargetReliability,
    Topic,
    TurnoutScenario,
)
from backend.schemas.common import Erasable, ORMModel, Plain, PlainLines, WriteModel, consent
from backend.schemas.content import Image
from backend.schemas.messages import BODY_MAX


class CampaignRead(ORMModel):
    id: uuid.UUID
    candidate: uuid.UUID | None = None
    # The candidate and seat in words, for display.
    candidate_name: str = ""
    candidate_username: str = ""
    seat: str = ""
    area_name: str = ""
    title: str
    office_level: OfficeLevel
    county: uuid.UUID | None = Field(default=None, validation_alias="county_id")
    constituency: uuid.UUID | None = Field(default=None, validation_alias="constituency_id")
    ward: uuid.UUID | None = Field(default=None, validation_alias="ward_id")
    election_date: date | None
    operational_grain: OperationalGrain
    created_at: datetime
    # Closed after the election: the workspace is read-only.
    closed_at: datetime | None = None

    @field_validator("candidate", mode="before")
    @classmethod
    def _candidate_id(cls, value: object) -> object:
        """The candidate arrives as the related login; the API sends its id."""
        return getattr(value, "id", value)


class SetupSummary(ORMModel):
    """What generating the targets produced."""

    grain: OperationalGrain
    units: int
    total_registered: int
    win_number: int
    note: str | None = None


class TargetRead(ORMModel):
    id: uuid.UUID
    campaign: uuid.UUID = Field(validation_alias="campaign_id")
    ward: uuid.UUID = Field(validation_alias="ward_id")
    ward_name: str = Field(validation_alias=AliasPath("ward", "name"))
    constituency: uuid.UUID = Field(validation_alias=AliasPath("ward", "constituency_id"))
    constituency_name: str = Field(validation_alias=AliasPath("ward", "constituency", "name"))
    registration_centre: uuid.UUID | None = Field(
        default=None, validation_alias="registration_centre_id"
    )
    centre_name: str | None = Field(
        default=None, validation_alias=AliasPath("registration_centre", "name")
    )
    registered_voters: int | None
    projected_turnout_pct: Decimal | None
    turnout_scenario: TurnoutScenario
    turnout_overridden: bool
    ward_weight: Decimal | None
    reliability: TargetReliability
    votes_needed: int | None
    votes_committed: int
    votes_remaining: int | None
    progress_pct: float


class TargetCreate(WriteModel):
    campaign: uuid.UUID
    ward: uuid.UUID
    registration_centre: uuid.UUID | None = None
    votes_committed: int = Field(default=0, ge=0)


class MobilizerRead(ORMModel):
    id: uuid.UUID
    campaign: uuid.UUID = Field(validation_alias="campaign_id")
    ward: uuid.UUID | None = Field(default=None, validation_alias="ward_id")
    ward_name: str | None = Field(default=None, validation_alias=AliasPath("ward", "name"))
    registration_centre: uuid.UUID | None = Field(
        default=None, validation_alias="registration_centre_id"
    )
    user: uuid.UUID | None = Field(default=None, validation_alias="user_id")
    full_name: str
    phone: str
    # Contacts they signed up, in all and in the last 7 days.
    contacts: int = 0
    contacts_week: int = 0
    created_at: datetime


class MobilizerCreate(WriteModel):
    campaign: uuid.UUID
    ward: uuid.UUID | None = None
    registration_centre: uuid.UUID | None = None
    user: uuid.UUID | None = None
    full_name: str = Field(min_length=1, max_length=150)
    phone: str = Field(default="", max_length=20)


class MobilizerUpdate(WriteModel):
    """Fields left out stay as they are; a ward of null leaves the mobilizer unassigned."""

    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=20)
    ward: uuid.UUID | None = None
    registration_centre: uuid.UUID | None = None


class EventRead(ORMModel):
    id: uuid.UUID
    campaign: uuid.UUID = Field(validation_alias="campaign_id")
    ward: uuid.UUID = Field(validation_alias="ward_id")
    ward_name: str = Field(validation_alias=AliasPath("ward", "name"))
    registration_centre: uuid.UUID | None = Field(
        default=None, validation_alias="registration_centre_id"
    )
    mobilizer: uuid.UUID | None = Field(default=None, validation_alias="mobilizer_id")
    title: str
    venue: str
    scheduled_date: datetime | None
    status: EventStatus
    number_reached: int
    number_attended: int
    turnout_pct: float
    # The QR code's link; only for the manager and the event's own ward team.
    signup_code: str | None = None
    signups_open: bool
    signups: int = 0
    published: bool = False
    description: str = ""
    image_url: str = ""


class EventSignups(WriteModel):
    open: bool


class CampaignSignups(ORMModel):
    """The campaign-wide sign-up link's code, and whether it takes sign-ups."""

    code: str
    open: bool


class EventCreate(WriteModel):
    campaign: uuid.UUID
    ward: uuid.UUID
    registration_centre: uuid.UUID | None = None
    mobilizer: uuid.UUID | None = None
    title: str = Field(default="", max_length=150)
    venue: str = Field(default="", max_length=150)
    scheduled_date: datetime | None = None
    status: EventStatus = EventStatus.PLANNED
    # On the public website; only those who edit the website may set these.
    published: bool = False
    description: str = Field(default="", max_length=2000)
    image_url: Image = ""


class EventUpdate(WriteModel):
    """Only the fields sent change."""

    title: Plain = Field(default="", min_length=1, max_length=150)
    venue: Plain = Field(default="", max_length=150)
    scheduled_date: datetime | None = None
    status: Literal["planned", "cancelled"] = "planned"


class EventWebsite(WriteModel):
    """Show or hide an event on the public website, with what it shows there."""

    published: bool
    description: str = Field(default="", max_length=2000)
    image_url: Image = ""


class PublicEventRead(ORMModel):
    """An event as the public website shows it: no counts, no team."""

    id: uuid.UUID
    title: str
    description: str
    image_url: str
    venue: str
    scheduled_date: datetime | None
    ward: uuid.UUID = Field(validation_alias="ward_id")
    ward_name: str = Field(validation_alias=AliasPath("ward", "name"))
    # The public sign-up link's code while sign-ups are open.
    signup_code: str | None = None


class EventRecord(WriteModel):
    """Who was invited, and who came."""

    number_reached: int = Field(ge=0)
    number_attended: int = Field(ge=0)

    @field_validator("number_attended")
    @classmethod
    def _no_more_than_reached(cls, value: int, info: ValidationInfo) -> int:
        reached: Any = info.data.get("number_reached")
        if reached is not None and value > reached:
            raise ValueError("Attendance cannot exceed the number reached.")
        return value


class SupporterRead(Erasable, ORMModel):
    id: uuid.UUID
    campaign: uuid.UUID = Field(validation_alias="campaign_id")
    ward: uuid.UUID | None = Field(default=None, validation_alias="ward_id")
    registration_centre: uuid.UUID | None = Field(
        default=None, validation_alias="registration_centre_id"
    )
    mobilizer: uuid.UUID | None = Field(default=None, validation_alias="mobilizer_id")
    full_name: str
    phone: str
    support_level: SupportLevel
    consent_given: bool
    sms_consent: bool
    notes: str = ""
    created_at: datetime


class WeekFigures(ORMModel):
    """What seven days brought in; events count by the day they were held."""

    contacts: int
    volunteers: int
    messages: int
    events: int
    attended: int
    contributions_kes: int
    payouts_kes: int


class RaisedRead(ORMModel):
    """How many questions one ward sent about one topic; no ward when the sender gave none."""

    topic: Topic
    ward_name: str
    count: int


class WeekRead(ORMModel):
    """The last 7 days beside the 7 before them, what still waits in the inbox, and what the
    website's questions have been about since the start."""

    this_week: WeekFigures
    last_week: WeekFigures
    inbox_open: int
    raised: list[RaisedRead]


class SupporterCounts(ORMModel):
    """The caller's visible contacts, counted; the same rows the list pages through."""

    total: int
    supporters: int
    undecided: int
    consent_missing: int


class ConsentWording(ORMModel):
    """The wording a sign-up form shows beside its consent box."""

    consent_wording: str
    sms_consent_wording: str


class SupporterUpdate(WriteModel):
    """Only the fields sent change."""

    full_name: Plain = Field(default="", min_length=1, max_length=150)
    phone: Plain = Field(default="", max_length=20)
    support_level: SupportLevel = SupportLevel.UNDECIDED
    ward: uuid.UUID | None = None
    registration_centre: uuid.UUID | None = None
    notes: PlainLines = Field(default="", max_length=2000)


class SupporterCreate(WriteModel):
    campaign: uuid.UUID
    ward: uuid.UUID | None = None
    registration_centre: uuid.UUID | None = None
    mobilizer: uuid.UUID | None = None
    full_name: str = Field(min_length=1, max_length=150)
    phone: str = Field(default="", max_length=20)
    support_level: SupportLevel = SupportLevel.UNDECIDED
    consent_given: consent()
    # Ticked only when they also agree to campaign texts.
    sms_consent: bool = False


class EventInvite(WriteModel):
    """Who to invite, and what to say."""

    # Six SMS parts with the opt-out line added.
    message: str = Field(min_length=1, max_length=BODY_MAX)
    # Who gets it by support level; opposed contacts only when picked.
    support_levels: list[SupportLevel] = Field(
        default_factory=lambda: [SupportLevel.SUPPORTER, SupportLevel.UNDECIDED],
        min_length=1,
        max_length=3,
    )
    whole_campaign: bool = False
    dry_run: bool = False
    # Bulk political texts go out in English or Kiswahili only; the sender confirms which.
    language: Literal["en", "sw"] = "en"


class InviteRecipient(ORMModel):
    phone: str
    status: str
    detail: str = ""


class EventInviteResult(ORMModel):
    """`delivered` is False whenever nothing left."""

    provider: str
    delivered: bool
    dry_run: bool
    message: str
    parts: int
    supporters_matched: int
    requested: int
    # Numbers left out because they asked this campaign for no texts.
    opted_out: int
    accepted: list[InviteRecipient]
    rejected: list[InviteRecipient]
    detail: str
    number_reached: int
    # How many numbers the run holds, and where it stands; None for a preview.
    queued: int = 0
    run_status: str | None = None
    # Numbers to text x parts x the price of one part.
    estimated_cost_cents: int = 0


class TargetRefresh(WriteModel):
    campaign: uuid.UUID
