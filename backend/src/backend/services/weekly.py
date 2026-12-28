"""The week in figures, this one beside the last, for the leads' summary to the candidate."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import (
    DataRequestStatus,
    Event,
    EventStatus,
    InboxItem,
    PayInStatus,
    Payment,
    PaymentIn,
    PaymentStatus,
    Supporter,
    VolunteerProfile,
    Ward,
)
from backend.schemas.campaign import RaisedRead, WeekFigures, WeekRead

WEEK = timedelta(days=7)


async def summary(session: AsyncSession, campaign_id: uuid.UUID) -> WeekRead:
    now = datetime.now(UTC)
    waiting = await session.scalar(
        select(func.count()).where(
            InboxItem.campaign_id == campaign_id, InboxItem.status == DataRequestStatus.OPEN
        )
    )
    return WeekRead(
        this_week=await _figures(session, campaign_id, now - WEEK, now),
        last_week=await _figures(session, campaign_id, now - 2 * WEEK, now - WEEK),
        inbox_open=waiting or 0,
        raised=await _raised(session, campaign_id),
    )


async def _raised(session: AsyncSession, campaign_id: uuid.UUID) -> list[RaisedRead]:
    """The questions with a topic, counted by topic and ward."""
    rows = await session.execute(
        select(InboxItem.topic, Ward.name, func.count())
        .outerjoin(Ward, Ward.id == InboxItem.ward_id)
        .where(InboxItem.campaign_id == campaign_id, InboxItem.topic.is_not(None))
        .group_by(InboxItem.topic, Ward.id, Ward.name)
    )
    return [RaisedRead(topic=t, ward_name=ward or "", count=n) for t, ward, n in rows]


async def _figures(
    session: AsyncSession, campaign_id: uuid.UUID, since: datetime, until: datetime
) -> WeekFigures:
    async def total(model, column, value, *where) -> int:  # type: ignore[no-untyped-def]
        return await session.scalar(
            select(func.coalesce(value, 0)).where(
                model.campaign_id == campaign_id, column >= since, column < until, *where
            )
        )

    rows = func.count()
    held = (Event, Event.scheduled_date)
    done = Event.status == EventStatus.DONE
    return WeekFigures(
        contacts=await total(Supporter, Supporter.created_at, rows),
        volunteers=await total(VolunteerProfile, VolunteerProfile.created_at, rows),
        messages=await total(InboxItem, InboxItem.created_at, rows),
        events=await total(*held, rows, done),
        attended=await total(*held, func.sum(Event.number_attended), done),
        contributions_kes=await total(
            PaymentIn,
            PaymentIn.paid_at,
            func.sum(PaymentIn.amount_kes),
            PaymentIn.status == PayInStatus.PAID,
        ),
        payouts_kes=await total(
            Payment,
            Payment.paid_at,
            func.sum(Payment.amount_kes),
            Payment.status == PaymentStatus.PAID,
        ),
    )
