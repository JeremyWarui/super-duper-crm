"""Made-up questions for the demo's inbox and its count of what people raise. Each is named
"Sample", at an example.com address that reaches nobody."""

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import InboxItem, InboxKind, Topic
from backend.services.campaign_page import campaign
from backend.services.errors import Refused
from backend.services.targets import wards_in_area

# Topic, which of the seat's wards it comes from (None for no ward given), sender, question.
QUESTIONS = [
    (Topic.WATER, 0, "Wanjiku", "The borehole has been broken since October. When is the repair?"),
    (Topic.WATER, 0, "Lekishon", "We walk 5 km for water. Can the school get a tank?"),
    (Topic.WATER, 1, "Naserian", "Will the water pan be cleaned before the dry season?"),
    (Topic.ROADS, 0, "Kamau", "The road to the market is impassable when it rains."),
    (Topic.ROADS, 2, "Achieng", "When will our road be graded?"),
    (Topic.EDUCATION, 3, "Mutiso", "How do I apply for a bursary for my daughter?"),
    (Topic.HEALTH, 2, "Chebet", "The dispensary has had no medicine for two weeks."),
    (Topic.JOBS, 3, "Otieno", "What will you do for young people without work?"),
    (Topic.FARMING, 1, "Muthoni", "Can farmers get subsidised seed before planting?"),
    (Topic.SECURITY, None, "Hassan", "There are no street lights near the bus stage."),
]
CONTACTS = [f"sample{n}@example.com" for n in range(1, len(QUESTIONS) + 1)]


async def seed_demo_questions(session: AsyncSession, *, clear: bool = False) -> int:
    """Replace the sample questions in the installation's inbox, or with `clear` only remove
    them; returns how many are there now. Tells nobody. Commits."""
    found = await campaign(session)
    wards = await wards_in_area(session, found)
    if not wards and not clear:
        raise Refused("The seat has no wards yet. Run campaign-crm seed first.")
    await session.execute(
        delete(InboxItem).where(InboxItem.campaign_id == found.id, InboxItem.contact.in_(CONTACTS))
    )
    if not clear:
        session.add_all(
            InboxItem(
                campaign_id=found.id,
                kind=InboxKind.QUESTION,
                name=f"Sample {sender}",
                contact=contact,
                body=question,
                topic=topic,
                ward_id=None if ward is None else wards[ward % len(wards)].id,
            )
            for contact, (topic, ward, sender, question) in zip(CONTACTS, QUESTIONS, strict=True)
        )
    await session.commit()
    return 0 if clear else len(QUESTIONS)
