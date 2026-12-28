"""The ground team: who works which ward."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from backend.api.deps import SessionDep, require
from backend.api.scope import (
    all_rows,
    load,
    require_in_area,
    require_visible,
    require_visible_campaign,
    require_ward_in_campaign,
    scoped,
)
from backend.models import Campaign, Mobilizer, Supporter, User, UserRole, Ward
from backend.schemas.campaign import MobilizerCreate, MobilizerRead, MobilizerUpdate
from backend.services.accounts import add_mobilizer, leave, move_mobilizer
from backend.services.errors import Refused

router = APIRouter(prefix="/mobilizers", tags=["mobilizers"])

LOADED = (selectinload(Mobilizer.ward),)
Reader = Annotated[User, Depends(require("mobilizers.read"))]
Writer = Annotated[User, Depends(require("mobilizers.write"))]


@router.get("/", response_model=list[MobilizerRead])
async def list_mobilizers(
    session: SessionDep, user: Reader, campaign: uuid.UUID | None = None
) -> list[MobilizerRead]:
    """The ground team by ward, each with the contacts they signed up."""
    statement = await scoped(
        session, user, select(Mobilizer).options(*LOADED), Mobilizer, campaign, "mobilizers.read"
    )
    statement = statement.outerjoin(Ward, Mobilizer.ward_id == Ward.id)
    rows = await all_rows(session, statement.order_by(Ward.name.nulls_last(), Mobilizer.full_name))
    week = Supporter.created_at >= datetime.now(UTC) - timedelta(days=7)
    counted = await session.execute(
        select(Supporter.mobilizer_id, func.count(), func.count().filter(week))
        .where(Supporter.mobilizer_id.in_([m.id for m in rows]))
        .group_by(Supporter.mobilizer_id)
    )
    counts = {who: {"contacts": n, "contacts_week": recent} for who, n, recent in counted}
    return [MobilizerRead.model_validate(m).model_copy(update=counts.get(m.id)) for m in rows]


@router.post("/", response_model=MobilizerRead, status_code=status.HTTP_201_CREATED)
async def create_mobilizer(
    payload: MobilizerCreate, session: SessionDep, user: Writer
) -> Mobilizer:
    """Add somebody to the campaign, on a free ward or none, optionally with a login."""
    campaign = await require_visible_campaign(session, user, payload.campaign)
    await require_ward_in_campaign(session, campaign, payload.ward, payload.registration_centre)
    await require_in_area(
        session, user, "mobilizers.write", payload.ward, payload.registration_centre
    )
    login = await _free_mobilizer(session, payload.user) if payload.user is not None else None
    mobilizer = await add_mobilizer(
        session,
        campaign,
        payload.ward,
        login,
        centre_id=payload.registration_centre,
        full_name=payload.full_name,
        phone=payload.phone,
    )
    await session.commit()
    return await load(session, Mobilizer, mobilizer.id, LOADED)


async def _free_mobilizer(session: SessionDep, user_id: uuid.UUID) -> User:
    """A mobilizer login with no ground row yet; 400 or 409 otherwise."""
    named = await session.get(User, user_id)
    if named is None:
        raise Refused("No such user.")
    if named.role is not UserRole.MOBILIZER:
        raise Refused(f"{named.username} is not a mobilizer.")
    if await session.scalar(select(Mobilizer.id).where(Mobilizer.user_id == user_id)) is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"{named.username} is already on the ground somewhere."
        )
    return named


@router.patch("/{mobilizer_id}/", response_model=MobilizerRead)
async def update_mobilizer(
    mobilizer_id: uuid.UUID, payload: MobilizerUpdate, session: SessionDep, user: Writer
) -> Mobilizer:
    """Rename, or move to a unit or to none; whoever held that unit is left unassigned."""
    mobilizer = await require_visible(
        session, user, Mobilizer, mobilizer_id, "mobilizer", "mobilizers.write"
    )
    fields = payload.model_dump(exclude_unset=True)
    if "ward" in fields or "registration_centre" in fields:
        # A field left out keeps its value; a new ward without a centre drops the old centre.
        ward_id = fields.get("ward", mobilizer.ward_id)
        if "registration_centre" in fields:
            centre_id = fields["registration_centre"]
        else:
            centre_id = None if "ward" in fields else mobilizer.registration_centre_id
        campaign = await session.get(Campaign, mobilizer.campaign_id)
        await require_ward_in_campaign(session, campaign, ward_id, centre_id)
        await require_in_area(session, user, "mobilizers.write", ward_id, centre_id)
        await move_mobilizer(session, campaign, mobilizer, ward_id, centre_id)
    for name in ("full_name", "phone"):
        if fields.get(name) is not None:
            setattr(mobilizer, name, fields[name])
    await session.commit()
    return await load(session, Mobilizer, mobilizer.id, LOADED)


@router.delete("/{mobilizer_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mobilizer(mobilizer_id: uuid.UUID, session: SessionDep, user: Writer) -> None:
    """Take somebody off the ground, and their login off the campaign."""
    mobilizer = await require_visible(
        session, user, Mobilizer, mobilizer_id, "mobilizer", "mobilizers.write"
    )
    if mobilizer.user_id is not None:
        await leave(session, mobilizer.campaign_id, mobilizer.user_id)
    await session.delete(mobilizer)
    await session.commit()
