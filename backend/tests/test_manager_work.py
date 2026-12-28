"""The manager's day: contributions that are seen and counted, contacts and events that can be
corrected, one inbox for what the public sends, and the week in figures."""

import uuid

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import (
    ConsentChannel,
    InboxItem,
    Notice,
    PayInMethod,
    PayInStatus,
    PaymentIn,
    SmsOptOut,
    Supporter,
    SupportLevel,
    UserRole,
)
from backend.services import texting
from backend.services.accounts import add_member
from backend.services.email import PracticeEmailProvider
from tests.conftest import World
from tests.factories import auth, make_user, sign_in, site_settings

GIFT = {"method": "stk", "amount_kes": 500, "name": "Wanjiru Kamau", "phone": "0712 345678"}
CODE = {**GIFT, "method": "manual", "mpesa_code": "SKL7Q2M9XA"}


@pytest.fixture
async def site(session: AsyncSession) -> None:
    session.add(site_settings(contact_email="office@example.com", mpesa_paybill="123456"))
    await session.commit()


def money(world: World, rest: str = "") -> str:
    return f"/api/campaigns/{world.campaign.id}/payments-in/{rest}"


async def notices(client: httpx.AsyncClient, world: World, role: str = "manager") -> list[str]:
    seen = await client.get("/api/notices/", headers=world.headers(role))
    return [n["text"] for n in seen.json() if not n["read_at"]]


async def contact(session: AsyncSession, world: World, **fields) -> Supporter:
    row = Supporter(
        **{
            "campaign_id": world.campaign.id,
            "ward_id": world.ward.id,
            "full_name": "Akinyi Odhiambo",
            "phone": "+254722000001",
            "consent_given": True,
            "sms_consent": True,
            **fields,
        }
    )
    session.add(row)
    await session.commit()
    return row


# Contributions.


async def test_the_leads_hear_of_gifts_once_until_they_look(
    client: httpx.AsyncClient, world: World, site: None
) -> None:
    for body in (GIFT, GIFT, CODE):
        assert (await client.post("/api/pay/contribution/", json=body)).status_code == 201

    assert sorted(await notices(client, world)) == ["Contribution to confirm", "New contribution"]
    assert len(await notices(client, world, "candidate")) == 2
    assert await notices(client, world, "mobilizer") == []


async def test_a_paid_gift_emails_a_numbered_receipt_and_a_code_does_once_confirmed(
    client: httpx.AsyncClient, world: World, site: None
) -> None:
    PracticeEmailProvider.outbox.clear()
    await client.post("/api/pay/contribution/", json={**CODE, "email": "w@example.com"})
    assert not PracticeEmailProvider.outbox

    row = (await client.get(money(world), headers=world.headers("manager"))).json()[0]
    done = await client.post(
        money(world, f"{row['id']}/confirm/"), headers=world.headers("manager")
    )

    (to, subject, body), number = PracticeEmailProvider.outbox[0], done.json()["receipt_no"]
    assert (to, subject) == ("w@example.com", f"Your receipt {number}")
    assert "KES 500" in body and "SKL7Q2M9XA" in body


async def test_totals_and_pages_cover_every_gift_past_the_first_page(
    client: httpx.AsyncClient, session: AsyncSession, world: World
) -> None:
    session.add_all(
        PaymentIn(
            method=PayInMethod.STK,
            status=PayInStatus.PAID,
            campaign_id=world.campaign.id,
            amount_kes=1000,
            payer_name="Otieno" if n else "Zawadi",
            payer_phone="+254700000000",
            reference=f"r-{n}",
            provider="practice",
        )
        for n in range(230)
    )
    await session.commit()
    headers = world.headers("manager")

    totals = (await client.get(money(world, "totals/"), headers=headers)).json()
    found = (await client.get(money(world, "totals/?q=zawadi"), headers=headers)).json()
    last = (await client.get(money(world, "?limit=200&offset=200"), headers=headers)).json()
    export = await client.get(money(world, "export/"), headers=headers)

    assert (totals["paid"], totals["paid_kes"], found["paid_kes"]) == (230, 230_000, 1000)
    assert len(last) == 30
    assert len(export.text.strip().splitlines()) == 231


async def test_the_office_records_cash_and_the_public_cannot(
    client: httpx.AsyncClient, session: AsyncSession, world: World, site: None
) -> None:
    body = {"amount_kes": 25_000, "name": "Mama Njeri"}
    made = await client.post(money(world, "cash/"), json=body, headers=world.headers("manager"))
    refused = await client.post("/api/pay/contribution/", json={**GIFT, "method": "cash"})
    field = await client.post(money(world, "cash/"), json=body, headers=world.headers("mobilizer"))

    assert (made.status_code, made.json()["status"]) == (201, "paid")
    assert (refused.status_code, field.status_code) == (400, 403)
    row = await session.scalar(select(PaymentIn))
    assert row.decided_by_id == world.manager.id


async def test_a_closed_campaign_takes_no_gift_but_settles_the_code_that_waited(
    client: httpx.AsyncClient, session: AsyncSession, world: World, site: None
) -> None:
    await client.post("/api/pay/contribution/", json=CODE)
    row = await session.scalar(select(PaymentIn))
    world.campaign.closed_at = func.now()
    await session.commit()

    late = await client.post("/api/pay/contribution/", json=GIFT)
    offered = await client.get("/api/pay/options/")
    settled = await client.post(
        money(world, f"{row.id}/confirm/"), headers=world.headers("manager")
    )
    cash = await client.post(
        money(world, "cash/"),
        json={"amount_kes": 500, "name": "Late"},
        headers=world.headers("manager"),
    )

    assert (late.status_code, offered.json()["open"]) == (400, False)
    assert (settled.status_code, cash.status_code) == (200, 403)


# Contacts and events.


async def test_a_contact_won_over_counts_and_only_sent_fields_change(
    client: httpx.AsyncClient, session: AsyncSession, world: World
) -> None:
    row = await contact(session, world)
    path = f"/api/supporters/{row.id}/"
    changed = await client.patch(
        path,
        json={"support_level": "supporter", "notes": "Wants the borehole fixed."},
        headers=world.headers("manager"),
    )
    moved = await client.patch(
        path, json={"ward": str(world.other_ward.id)}, headers=world.headers("manager")
    )
    summary = await client.get(
        f"/api/supporters/summary/?ward={world.other_ward.id}", headers=world.headers("manager")
    )

    assert changed.json()["support_level"] == "supporter", changed.text
    assert (moved.json()["full_name"], moved.json()["notes"]) == (
        "Akinyi Odhiambo",
        "Wants the borehole fixed.",
    )
    assert summary.json()["supporters"] == 1


async def test_a_new_number_must_be_free_and_keeps_a_stop(
    client: httpx.AsyncClient, session: AsyncSession, world: World
) -> None:
    row = await contact(session, world)
    await contact(session, world, phone="+254722000002")
    session.add(SmsOptOut(phone=row.phone, campaign_id=world.campaign.id, source="stop"))
    await session.commit()
    path, headers = f"/api/supporters/{row.id}/", world.headers("manager")

    taken = await client.patch(path, json={"phone": "0722 000002"}, headers=headers)
    fixed = await client.patch(path, json={"phone": "0722 000003"}, headers=headers)

    assert taken.status_code == 400
    assert (fixed.json()["phone"], fixed.json()["sms_consent"]) == ("+254722000003", False)


async def test_a_mobilizer_corrects_only_the_contacts_they_signed_up(
    client: httpx.AsyncClient, session: AsyncSession, world: World
) -> None:
    mine = await contact(session, world, mobilizer_id=world.mobilizer.id)
    other = await contact(session, world, phone="+254722000002")
    headers, body = world.headers("mobilizer"), {"support_level": "supporter"}

    assert (
        await client.patch(f"/api/supporters/{mine.id}/", json=body, headers=headers)
    ).status_code == 200
    assert (
        await client.patch(f"/api/supporters/{other.id}/", json=body, headers=headers)
    ).status_code == 404


async def test_an_event_moves_then_a_cancelled_one_leaves_the_website_and_strategy(
    client: httpx.AsyncClient, world: World, site: None
) -> None:
    headers = world.headers("manager")
    made = await client.post(
        "/api/events/",
        json={
            "campaign": str(world.campaign.id),
            "ward": str(world.ward.id),
            "title": "Rally",
            "scheduled_date": "2099-01-04",
            "published": True,
        },
        headers=headers,
    )
    path = f"/api/events/{made.json()['id']}/"
    moved = await client.patch(
        path,
        json={"venue": "Zimmerman grounds", "scheduled_date": "2099-01-05T14:00:00+03:00"},
        headers=headers,
    )
    shown = (await client.get("/api/website/events/")).json()[0]
    await client.patch(path, json={"status": "cancelled"}, headers=headers)
    units = (await client.get("/api/strategy/", headers=headers)).json()["units"]

    assert (moved.json()["title"], shown["venue"]) == ("Rally", "Zimmerman grounds")
    assert shown["scheduled_date"].startswith("2099-01-05")
    assert (await client.get("/api/website/events/")).json() == []
    assert sum(u["events"] for u in units) == 0


async def test_a_recorded_event_stays_as_recorded(client: httpx.AsyncClient, world: World) -> None:
    headers = world.headers("manager")
    body = {"campaign": str(world.campaign.id), "ward": str(world.ward.id), "status": "done"}
    made = await client.post("/api/events/", json=body, headers=headers)
    late = await client.patch(
        f"/api/events/{made.json()['id']}/", json={"title": "Other"}, headers=headers
    )
    assert late.status_code == 400


# The inbox.

ASK = {
    "name": "Mzee Kariuki",
    "contact": "0733 111222",
    "question": "When will the Githurai road be fixed?",
    "consent_given": True,
}


def inbox(world: World, rest: str = "") -> str:
    return f"/api/campaigns/{world.campaign.id}/inbox/{rest}"


async def test_a_question_is_given_to_someone_who_sees_only_theirs_and_answers_it(
    client: httpx.AsyncClient, session: AsyncSession, world: World, site: None
) -> None:
    comms = await make_user(session, username="comms1", role=UserRole.COMMS)
    await add_member(session, world.campaign.id, comms)
    await session.commit()
    theirs, headers = auth(await sign_in(client, "comms1")), world.headers("manager")

    asked = await client.post("/api/website/questions/", json=ASK)
    unticked = await client.post("/api/website/questions/", json={**ASK, "consent_given": False})
    item = (await client.get(inbox(world), headers=headers)).json()[0]
    before = (await client.get(inbox(world), headers=theirs)).json()
    given = await client.patch(
        inbox(world, f"{item['id']}/"), json={"owner": str(comms.id)}, headers=headers
    )
    handed_on = await client.patch(
        inbox(world, f"{item['id']}/"), json={"owner": str(world.manager.id)}, headers=theirs
    )
    done = await client.patch(
        inbox(world, f"{item['id']}/"),
        json={"note": "Called him.", "status": "done"},
        headers=theirs,
    )

    assert (asked.status_code, unticked.status_code) == (201, 400)
    assert await notices(client, world) == ["New in the inbox: question"]
    assert (item["kind"], item["contact"], before) == ("question", "+254733111222", [])
    assert given.json()["owner_name"] and handed_on.status_code == 400
    assert (done.json()["status"], done.json()["note"]) == ("done", "Called him.")
    assert (
        await session.scalar(select(Notice.text).where(Notice.user_id == comms.id))
        == "Yours to answer: question"
    )


async def test_an_agent_or_mobilizer_cannot_be_given_a_message(
    client: httpx.AsyncClient, world: World, site: None
) -> None:
    await client.post("/api/website/questions/", json=ASK)
    headers = world.headers("manager")
    item = (await client.get(inbox(world), headers=headers)).json()[0]
    refused = await client.patch(
        inbox(world, f"{item['id']}/"),
        json={"owner": str(world.mobilizer_user.id)},
        headers=headers,
    )
    assert refused.status_code == 400


async def test_a_volunteer_waits_in_the_inbox_until_made_active_and_leaves_with_their_details(
    client: httpx.AsyncClient, session: AsyncSession, world: World, site: None
) -> None:
    from backend.models import CandidateProfile

    session.add(CandidateProfile(campaign_id=world.campaign.id, published=True))
    await session.commit()
    body = {
        "first_name": "Asha",
        "last_name": "Noor",
        "phone": "0722 000111",
        "ward": str(world.ward.id),
        "profession": "teacher",
        "areas": ["barazas"],
        "preferred_contact": "whatsapp",
        "consent_given": True,
    }
    joined = await client.post("/api/site/volunteer/", json=body)
    headers = world.headers("manager")
    item = (await client.get(inbox(world), headers=headers)).json()[0]
    volunteers = f"/api/campaigns/{world.campaign.id}/volunteers/"
    person = (await client.get(volunteers, headers=headers)).json()[0]
    await client.patch(f"{volunteers}{person['id']}/", json={"status": "active"}, headers=headers)
    waiting = (await client.get(inbox(world), headers=headers)).json()
    code = joined.json()["withdraw_code"]
    await client.post(f"/api/website/volunteer/withdraw/{code}/")

    assert (item["kind"], item["name"], item["contact"]) == (
        "volunteer",
        "Asha Noor",
        "+254722000111",
    )
    assert "Barazas" in item["body"] and "WhatsApp" in item["body"]
    assert waiting == []
    assert await session.scalar(select(func.count()).select_from(InboxItem)) == 0


async def test_a_text_reply_reaches_the_inbox_a_stop_does_not_and_erasure_takes_it(
    client: httpx.AsyncClient, session: AsyncSession, world: World
) -> None:
    row = await contact(session, world)
    await texting.receive(session, "in-1", row.phone, "20880", "Nitakuja. Saa ngapi?")
    await texting.receive(session, "in-2", "+254722000009", "20880", "STOP")
    headers = world.headers("manager")
    items = (await client.get(inbox(world), headers=headers)).json()

    assert [(i["kind"], i["name"], i["body"]) for i in items] == [
        ("text", "Akinyi Odhiambo", "Nitakuja. Saa ngapi?")
    ]
    await client.post(
        f"/api/campaigns/{world.campaign.id}/data/supporters/{row.id}/erase/", headers=headers
    )
    assert (await client.get(inbox(world), headers=headers)).json() == []


async def test_the_leads_delete_a_message(
    client: httpx.AsyncClient, world: World, site: None
) -> None:
    await client.post("/api/website/questions/", json=ASK)
    headers = world.headers("manager")
    item = (await client.get(inbox(world), headers=headers)).json()[0]
    gone = await client.delete(inbox(world, f"{item['id']}/"), headers=headers)
    assert gone.status_code == 204
    assert (await client.get(inbox(world), headers=headers)).json() == []


# The week, mobilizers and imports.


async def test_the_week_and_each_mobilizers_contacts_are_counted(
    client: httpx.AsyncClient, session: AsyncSession, world: World, site: None
) -> None:
    await contact(session, world, mobilizer_id=world.mobilizer.id)
    await client.post("/api/pay/contribution/", json=GIFT)
    path = f"/api/campaigns/{world.campaign.id}/weekly/"
    week = (await client.get(path, headers=world.headers("manager"))).json()
    team = (await client.get("/api/mobilizers/", headers=world.headers("manager"))).json()

    assert (week["this_week"]["contacts"], week["this_week"]["contributions_kes"]) == (1, 500)
    assert (week["last_week"]["contacts"], week["this_week"]["attended"]) == (0, 0)
    assert (team[0]["contacts"], team[0]["contacts_week"]) == (1, 1)
    assert (await client.get(path, headers=world.headers("mobilizer"))).status_code == 403


async def test_questions_are_counted_by_topic_and_ward(
    client: httpx.AsyncClient, session: AsyncSession, world: World, site: None
) -> None:
    here = {**ASK, "topic": "roads", "ward": str(world.ward.id)}
    outside = await client.post("/api/website/questions/", json={**here, "ward": str(uuid.uuid4())})
    unknown = await client.post("/api/website/questions/", json={**here, "topic": "weather"})
    for body in (here, here, {**ASK, "topic": "water"}, ASK):
        assert (await client.post("/api/website/questions/", json=body)).status_code == 201
    headers = world.headers("manager")
    items = (await client.get(inbox(world), headers=headers)).json()
    week = (await client.get(f"/api/campaigns/{world.campaign.id}/weekly/", headers=headers)).json()

    assert (outside.status_code, unknown.status_code) == (400, 400)
    assert (items[0]["topic"], items[0]["ward_name"]) == ("roads", world.ward.name)
    assert sorted((r["topic"], r["ward_name"], r["count"]) for r in week["raised"]) == [
        ("roads", world.ward.name, 2),
        ("water", "", 1),
    ]


async def test_sample_questions_are_replaced_and_cleared_leaving_real_ones(
    client: httpx.AsyncClient, session: AsyncSession, world: World, site: None
) -> None:
    from backend.seed.demo_questions import QUESTIONS, seed_demo_questions

    await client.post("/api/website/questions/", json=ASK)

    async def names() -> list[str]:
        return list(await session.scalars(select(InboxItem.name)))

    await seed_demo_questions(session)
    await seed_demo_questions(session)
    assert len(await names()) == len(QUESTIONS) + 1
    await seed_demo_questions(session, clear=True)
    assert await names() == [ASK["name"]]


async def test_a_list_is_checked_then_imported_skipping_numbers_already_there(
    client: httpx.AsyncClient, session: AsyncSession, world: World
) -> None:
    await contact(session, world)
    body = {
        "campaign": str(world.campaign.id),
        "csv": "Name,Phone,Ward,Support,SMS\n"
        "Akinyi,0722000001,Zimmerman,supporter,yes\n"
        "Brian,0722000002,githurai,Supporter,yes\n"
        "Chebet,0722000003,1393,,\n",
        "consent_given": True,
        "dry_run": True,
    }
    path, headers = "/api/supporters/import/", world.headers("manager")

    async def rows() -> int:
        return await session.scalar(select(func.count()).select_from(Supporter))

    checked = await client.post(path, json=body, headers=headers)
    assert (checked.json()["counts"], await rows()) == ({"skipped": 1, "created": 2}, 1)
    done = await client.post(path, json={**body, "dry_run": False}, headers=headers)
    assert (done.json()["applied"], await rows()) == (True, 3)

    brian = await session.scalar(select(Supporter).where(Supporter.phone == "+254722000002"))
    assert (brian.ward_id, brian.support_level, brian.sms_consent, brian.consent_channel) == (
        world.other_ward.id,
        SupportLevel.SUPPORTER,
        True,
        ConsentChannel.IMPORT,
    )


async def test_one_bad_row_or_no_consent_imports_nothing(
    client: httpx.AsyncClient, session: AsyncSession, world: World
) -> None:
    body = {
        "campaign": str(world.campaign.id),
        "csv": "name,phone,ward\nBrian,0722000002,Githurai\nChebet,12,Nowhere\n",
        "consent_given": True,
    }
    path, headers = "/api/supporters/import/", world.headers("manager")
    bad = await client.post(path, json=body, headers=headers)
    unticked = await client.post(path, json={**body, "consent_given": False}, headers=headers)
    field = await client.post(path, json=body, headers=world.headers("mobilizer"))

    assert "Line 3" in bad.json()["detail"]
    assert (bad.status_code, unticked.status_code, field.status_code) == (400, 400, 403)
    assert await session.scalar(select(func.count()).select_from(Supporter)) == 0
