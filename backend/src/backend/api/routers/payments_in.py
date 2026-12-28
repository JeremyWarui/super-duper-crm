"""The campaign's contributions, where M-Pesa codes that payers report are confirmed or
rejected."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select

from backend.api.csv_export import cell, csv_response
from backend.api.deps import SessionDep, require
from backend.api.reads import payment_in_read
from backend.api.scope import VisibleCampaign
from backend.models import PayInMethod, PayInStatus, PaymentIn, User
from backend.schemas.payments_in import (
    CashContribution,
    PaymentInRow,
    PaymentsInTotals,
    PayReject,
)
from backend.services import payments_in
from backend.services.audit import record
from backend.services.clock import NAIROBI, as_utc
from backend.services.errors import NotFound
from backend.services.site import read_settings

router = APIRouter(prefix="/campaigns/{campaign_id}/payments-in", tags=["payments in"])

Treasurer = Annotated[User, Depends(require("contributions.read"))]
PAGE_MAX = 200
Q = Annotated[str, Query(max_length=100)]
CSV_COLUMNS = (
    "receipt_no",
    "date",
    "name",
    "phone",
    "email",
    "amount_kes",
    "paid_by",
    "mpesa_code",
    "status",
    "reason",
)


async def _campaign_row(session, campaign_id: uuid.UUID, payment_id: uuid.UUID) -> PaymentIn:
    row = await session.get(PaymentIn, payment_id)
    if row is None or row.campaign_id != campaign_id:
        raise NotFound("No such payment.")
    return row


@router.get("/", response_model=list[PaymentInRow])
async def campaign_list(
    session: SessionDep,
    user: Treasurer,
    campaign: VisibleCampaign,
    status_filter: Annotated[PayInStatus | Literal[""], Query(alias="status")] = "",
    q: Q = "",
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[PaymentInRow]:
    """The workspace's contributions, newest first, `limit` rows at a time."""
    rows = await session.scalars(
        payments_in.listed(select(PaymentIn), campaign.id, status_filter, q)
        .order_by(PaymentIn.created_at.desc(), PaymentIn.id)
        .offset(offset)
        .limit(limit)
    )
    return [payment_in_read(r, PaymentInRow) for r in rows]


@router.get("/totals/", response_model=PaymentsInTotals)
async def campaign_totals(
    session: SessionDep, user: Treasurer, campaign: VisibleCampaign, q: Q = ""
) -> dict:
    return await payments_in.totals(session, campaign.id, q)


@router.get("/export/")
async def campaign_export(
    session: SessionDep, user: Treasurer, campaign: VisibleCampaign
) -> Response:
    """Every contribution as CSV, for the campaign's return to the Commission; audited."""
    rows = list(
        await session.scalars(
            payments_in.listed(select(PaymentIn), campaign.id).order_by(PaymentIn.created_at)
        )
    )
    record(
        session,
        actor=user,
        action="pay_in.export",
        subject_type="payment_in",
        campaign_id=campaign.id,
        detail={"rows": len(rows)},
    )
    await session.commit()
    return csv_response(
        "contributions.csv",
        CSV_COLUMNS,
        (
            [
                r.receipt_no,
                as_utc(r.paid_at or r.created_at).astimezone(NAIROBI).date().isoformat(),
                cell(r.payer_name),
                r.payer_phone,
                cell(r.payer_email),
                str(r.amount_kes),
                r.method.label,
                cell(r.mpesa_code),
                r.status.label,
                cell(r.reason),
            ]
            for r in rows
        ),
    )


@router.post("/cash/", response_model=PaymentInRow, status_code=status.HTTP_201_CREATED)
async def campaign_cash(
    payload: CashContribution, session: SessionDep, user: Treasurer, campaign: VisibleCampaign
) -> PaymentInRow:
    """Cash the office took in person: paid at once, under the name of who recorded it."""
    row = await payments_in.start(
        session,
        site=await read_settings(session),
        method=PayInMethod.CASH,
        campaign_id=campaign.id,
        actor=user,
        **payload.model_dump(),
    )
    return payment_in_read(row, PaymentInRow)


@router.post("/{payment_id}/confirm/", response_model=PaymentInRow)
async def campaign_confirm(
    payment_id: uuid.UUID, session: SessionDep, user: Treasurer, campaign: VisibleCampaign
) -> PaymentInRow:
    row = await _campaign_row(session, campaign.id, payment_id)
    return payment_in_read(await payments_in.confirm(session, row, actor=user), PaymentInRow)


@router.post("/{payment_id}/reject/", response_model=PaymentInRow)
async def campaign_reject(
    payment_id: uuid.UUID,
    payload: PayReject,
    session: SessionDep,
    user: Treasurer,
    campaign: VisibleCampaign,
) -> PaymentInRow:
    row = await _campaign_row(session, campaign.id, payment_id)
    return payment_in_read(
        await payments_in.reject(session, row, payload.reason, actor=user), PaymentInRow
    )
