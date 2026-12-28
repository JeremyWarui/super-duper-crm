"""What the public sent the campaign and someone should answer: a question from the website, a
volunteer, or a reply to a text."""

import uuid

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.base import (
    Base,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    campaign_ref,
    choice_type,
    user_ref,
)
from backend.models.enums import DataRequestStatus, InboxKind
from backend.models.user import User
from backend.models.volunteer import VolunteerProfile


class InboxItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "inbox_items"

    campaign_id: Mapped[uuid.UUID] = campaign_ref()
    kind: Mapped[InboxKind] = mapped_column(choice_type(InboxKind, "inbox_kind"))
    # Blank for a volunteer, whose details stay on their own row and go when it goes.
    name: Mapped[str] = mapped_column(String(150), default="")
    contact: Mapped[str] = mapped_column(String(254), default="", index=True)
    body: Mapped[str] = mapped_column(Text, default="")
    consent_wording: Mapped[str] = mapped_column(Text, default="")
    volunteer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("volunteer_profiles.id", ondelete="CASCADE"), default=None, index=True
    )
    owner_id: Mapped[uuid.UUID | None] = user_ref()
    status: Mapped[DataRequestStatus] = mapped_column(
        choice_type(DataRequestStatus, "inbox_status"), default=DataRequestStatus.OPEN, index=True
    )
    note: Mapped[str] = mapped_column(Text, default="")

    volunteer: Mapped[VolunteerProfile | None] = relationship()
    owner: Mapped[User | None] = relationship()
