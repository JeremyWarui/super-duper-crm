"""The campaign's inbox: what the public sent, who on the team answers it, and whether it is
answered."""

import uuid

from sqlalchemy import Select, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.db.session import first_or_refuse
from backend.models import (
    Campaign,
    CampaignMember,
    DataRequestStatus,
    InboxItem,
    InboxKind,
    User,
    VolunteerArea,
    VolunteerProfile,
)
from backend.schemas.inbox import InboxRead, InboxUpdate
from backend.services import notices
from backend.services.audit import record
from backend.services.errors import Refused
from backend.services.permissions import MAP, Reach, reach

LOADED = (
    selectinload(InboxItem.volunteer),
    selectinload(InboxItem.owner),
    selectinload(InboxItem.ward),
)


async def add(session: AsyncSession, campaign_id: uuid.UUID, kind: InboxKind, **fields) -> None:
    """Put something from the public in the inbox and tell the leads. Commits."""
    session.add(InboxItem(campaign_id=campaign_id, kind=kind, **fields))
    await session.commit()
    await notices.leads_once(
        session, campaign_id, f"New in the inbox: {kind.label.lower()}", notices.INBOX_PAGE
    )


async def add_text(
    session: AsyncSession, campaign_id: uuid.UUID | None, phone: str, name: str, body: str
) -> None:
    """A reply to a text, kept for the campaign that last texted the number, else the only one."""
    campaign_id = campaign_id or await session.scalar(
        select(Campaign.id).order_by(Campaign.created_at).limit(1)
    )
    if campaign_id is not None and body.strip():
        await add(session, campaign_id, InboxKind.TEXT, contact=phone, name=name, body=body.strip())


def visible(user: User, campaign_id: uuid.UUID) -> Select:
    """The items this login may see: all of them for the leads, else those given to them."""
    found = select(InboxItem).where(InboxItem.campaign_id == campaign_id).options(*LOADED)
    if reach(user, "inbox.read") is not Reach.ALL:
        found = found.where(InboxItem.owner_id == user.id)
    return found


def read(item: InboxItem) -> InboxRead:
    """An item as the page shows it; a volunteer's details come from their own row."""
    name, contact, body = item.name, item.contact, item.body
    if (v := item.volunteer) is not None:
        name = f"{v.first_name} {v.last_name}".strip()
        contact = "" if v.erased_at else v.phone
        body = f"{_helps_with(v)}. Prefers {v.preferred_contact.label}."
    return InboxRead(
        id=item.id,
        kind=item.kind,
        name=name,
        contact=contact,
        body=body,
        topic=item.topic,
        ward_name=item.ward.name if item.ward else "",
        status=item.status,
        note=item.note,
        owner=item.owner_id,
        owner_name=item.owner.display_name if item.owner else "",
        created_at=item.created_at,
    )


def _helps_with(volunteer: VolunteerProfile) -> str:
    labels = [
        volunteer.interest_other if area == VolunteerArea.OTHER else VolunteerArea(area).label
        for area in volunteer.interests
    ]
    return "Wants to help with " + ", ".join(filter(None, labels) or ["anything"])


async def change(
    session: AsyncSession,
    user: User,
    campaign_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: InboxUpdate,
) -> InboxItem:
    """Note, answer, reopen, or hand an item to someone on the team, who is told. Commits."""
    query = visible(user, campaign_id).where(InboxItem.id == item_id)
    item = await first_or_refuse(session, query, "message")
    fields = payload.model_dump(exclude_unset=True)
    new_owner = "owner" in fields and fields["owner"] not in (None, item.owner_id)
    if "owner" in fields:
        await _set_owner(session, user, item, fields["owner"])
    if "note" in fields:
        item.note = fields["note"]
    if "status" in fields:
        item.status = DataRequestStatus(fields["status"])
    record(
        session,
        actor=user,
        action="inbox.update",
        subject_type="inbox_item",
        subject_id=item.id,
        campaign_id=campaign_id,
        detail={"fields": sorted(fields)},
    )
    await session.commit()
    if new_owner:
        await notices.tell(
            session,
            campaign_id,
            [fields["owner"]],
            f"Yours to answer: {item.kind.label.lower()}",
            notices.INBOX_PAGE,
            sender_id=user.id,
        )
    return await session.scalar(query.execution_options(populate_existing=True))


async def _set_owner(
    session: AsyncSession, user: User, item: InboxItem, owner_id: uuid.UUID | None
) -> None:
    if reach(user, "inbox.read") is not Reach.ALL:
        raise Refused("Only the candidate or the manager says who answers.")
    if owner_id is not None and not await session.scalar(
        select(CampaignMember.id).where(
            CampaignMember.campaign_id == item.campaign_id,
            CampaignMember.user_id == owner_id,
            CampaignMember.role.in_(MAP["inbox.read"]),
        )
    ):
        raise Refused("Pick the candidate, the manager, a coordinator or a comms officer.")
    item.owner_id = owner_id


async def volunteer_seen(session: AsyncSession, volunteer_id: uuid.UUID) -> None:
    """A volunteer made active or inactive has been dealt with. The caller commits."""
    await session.execute(
        update(InboxItem)
        .where(InboxItem.volunteer_id == volunteer_id)
        .values(status=DataRequestStatus.DONE)
        .execution_options(synchronize_session=False)
    )


async def forget(session: AsyncSession, campaign_id: uuid.UUID, contact: str = "") -> None:
    """Delete what a contact sent, or everything sent when none is given. The caller commits."""
    gone = delete(InboxItem).where(InboxItem.campaign_id == campaign_id)
    if contact:
        gone = gone.where(InboxItem.contact == contact)
    await session.execute(gone.execution_options(synchronize_session=False))
