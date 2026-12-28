"""The campaign's inbox: questions from the website, volunteers and replies to texts."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import delete

from backend.api.deps import SessionDep, require
from backend.api.scope import VisibleCampaign
from backend.db.session import first_or_refuse
from backend.models import DataRequestStatus, InboxItem, User
from backend.schemas.inbox import InboxRead, InboxUpdate
from backend.services import inbox
from backend.services.audit import record

router = APIRouter(prefix="/campaigns/{campaign_id}/inbox", tags=["inbox"])

Reader = Annotated[User, Depends(require("inbox.read"))]
Lead = Annotated[User, Depends(require("inbox.read", whole=True))]


@router.get("/", response_model=list[InboxRead])
async def listing(
    session: SessionDep,
    user: Reader,
    campaign: VisibleCampaign,
    item_status: Annotated[DataRequestStatus, Query(alias="status")] = DataRequestStatus.OPEN,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[InboxRead]:
    """Open items oldest first, answered ones newest first, `limit` at a time."""
    when = InboxItem.created_at
    order = when.asc() if item_status is DataRequestStatus.OPEN else when.desc()
    rows = await session.scalars(
        inbox.visible(user, campaign.id)
        .where(InboxItem.status == item_status)
        .order_by(order, InboxItem.id)
        .offset(offset)
        .limit(limit)
    )
    return [inbox.read(row) for row in rows]


@router.patch("/{item_id}/", response_model=InboxRead)
async def change(
    item_id: uuid.UUID,
    payload: InboxUpdate,
    session: SessionDep,
    user: Reader,
    campaign: VisibleCampaign,
) -> InboxRead:
    return inbox.read(await inbox.change(session, user, campaign.id, item_id, payload))


@router.delete("/{item_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def remove(
    item_id: uuid.UUID, session: SessionDep, user: Lead, campaign: VisibleCampaign
) -> None:
    """Delete an item, for spam or when its sender asks."""
    query = inbox.visible(user, campaign.id).where(InboxItem.id == item_id)
    item = await first_or_refuse(session, query, "message")
    await session.execute(delete(InboxItem).where(InboxItem.id == item.id))
    record(
        session,
        actor=user,
        action="inbox.delete",
        subject_type="inbox_item",
        subject_id=item_id,
        campaign_id=campaign.id,
    )
    await session.commit()
