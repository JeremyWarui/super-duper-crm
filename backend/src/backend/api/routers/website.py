"""The public website: posts, homepage content, places, and news sign-ups."""

import uuid

from fastapi import APIRouter, Query, Request, status

from backend.api.deps import SessionDep, Today
from backend.api.limits import check
from backend.models import (
    AgendaIssue,
    Constituency,
    County,
    Document,
    Event,
    HeroSlide,
    InboxKind,
    PostKind,
    PostLabel,
    RegistrationCentre,
    Video,
    Ward,
)
from backend.schemas.campaign import PublicEventRead
from backend.schemas.common import Named
from backend.schemas.content import DocumentRead, IssueRead, PostRead, SlideRead, VideoRead
from backend.schemas.inbox import QuestionCreate
from backend.schemas.site import EMAIL, EMAIL_EXAMPLE
from backend.schemas.website import Received, Subscribe, Subscribed
from backend.services import campaign_page, content, geography, home, inbox, subscribers
from backend.services.access import workspace_access
from backend.services.accounts import clean_email
from backend.services.consent import QUESTION_WORDING
from backend.services.errors import Refused
from backend.services.ratelimit import RateLimit
from backend.services.sms import require_phone
from backend.services.targets import ward_in_area

router = APIRouter(prefix="/website", tags=["website"])

SUBSCRIBES = RateLimit(limit=20, window=3600)
UNSUBSCRIBES = RateLimit(limit=20, window=3600)
QUESTIONS = RateLimit(limit=10, window=3600)
UNSUBSCRIBE_PATH = "/unsubscribe/"

SUBSCRIBED = "Thank you. You will get our news there; the link below unsubscribes you."
ASKED = "Thank you. The campaign has your question and will answer you there."
UNSUBSCRIBED = (
    "Received. If this link came with a news sign-up, that contact gets no more news from us."
)


def _well_formed(code: str) -> bool:
    """Codes are url-safe and at most 32 characters; anything else matches nothing."""
    return len(code) <= 32 and code.replace("-", "").replace("_", "").isalnum() and code.isascii()


@router.get("/posts/", response_model=list[PostRead])
async def posts(
    session: SessionDep,
    today: Today,
    kind: PostKind,
    offset: int = Query(default=0, ge=0),
    label: PostLabel | None = None,
    county: uuid.UUID | None = None,
):
    """Published news, newest first and paged, optionally one label. Events are the campaign's
    own and come from /website/events/; asking for event posts finds none."""
    if kind is PostKind.EVENT:
        return []
    return await content.published_news(session, offset, label)


@router.get("/events/", response_model=list[PublicEventRead])
async def events(session: SessionDep, today: Today, ward: uuid.UUID | None = None) -> list:
    """Published events from today on, soonest first, optionally in one ward."""
    return [_public(e) for e in await content.published_events(session, today, ward)]


@router.get("/events/{event_id}/", response_model=PublicEventRead)
async def event(event_id: uuid.UUID, session: SessionDep) -> PublicEventRead:
    return _public(await content.published_event(session, event_id))


def _public(event: Event) -> PublicEventRead:
    shown = PublicEventRead.model_validate(event)
    shown.signup_code = event.signup_code if event.signups_open else None
    return shown


@router.get("/posts/{post_ref}/", response_model=PostRead)
async def post(post_ref: str, session: SessionDep):
    """A published news post by its slug or its id."""
    return await content.published_post(session, post_ref)


@router.get("/places/", response_model=list[Named])
async def places(
    session: SessionDep,
    county: uuid.UUID | None = None,
    constituency: uuid.UUID | None = None,
    ward: uuid.UUID | None = None,
) -> list[Named]:
    """Counties; a county's constituencies; a constituency's wards; or a ward's polling
    stations, by name."""
    if ward is not None:
        return await geography.places(session, RegistrationCentre, ward)
    if constituency is not None:
        return await geography.places(session, Ward, constituency)
    if county is not None:
        return await geography.places(session, Constituency, county)
    return await geography.places(session, County)


def _contact(raw: str) -> tuple[str, str]:
    """A phone or email as typed, checked, with the channel that reaches it."""
    if "@" not in raw:
        return require_phone(raw), "sms"
    email = clean_email(raw)
    if not EMAIL.match(email):
        raise Refused(EMAIL_EXAMPLE)
    return email, "email"


@router.post("/questions/", response_model=Received, status_code=status.HTTP_201_CREATED)
async def ask(payload: QuestionCreate, request: Request, session: SessionDep) -> Received:
    """A question or an issue for the campaign, put in its inbox."""
    check(QUESTIONS, request, "Too many questions from this device; try later.")
    contact, _ = _contact(payload.contact.strip())
    campaign = await campaign_page.campaign(session)
    access = await workspace_access(session, campaign.id)
    if not access.open:
        raise Refused(access.reason)
    if payload.ward is not None and not await ward_in_area(session, campaign, payload.ward):
        raise Refused("Pick a ward inside the seat this candidate is vying for.")
    await inbox.add(
        session,
        campaign.id,
        InboxKind.QUESTION,
        name=payload.name,
        contact=contact,
        body=payload.question.strip(),
        topic=payload.topic,
        ward_id=payload.ward,
        consent_wording=QUESTION_WORDING,
    )
    return Received(message=ASKED)


@router.post("/subscribe/", response_model=Subscribed, status_code=status.HTTP_201_CREATED)
async def subscribe(payload: Subscribe, request: Request, session: SessionDep) -> Subscribed:
    """Sign a phone or email up for news; a known contact gets the same answer."""
    check(SUBSCRIBES, request, "Too many sign-ups; try later.")
    contact, channel = _contact(payload.contact)
    code = await subscribers.subscribe(session, contact, channel)
    await session.commit()
    return Subscribed(message=SUBSCRIBED, unsubscribe_url=f"{UNSUBSCRIBE_PATH}{code}")


@router.post("/unsubscribe/{code}/", response_model=Received)
async def unsubscribe(code: str, request: Request, session: SessionDep) -> Received:
    """Remove a news sign-up by its code; the answer is the same for any code."""
    check(UNSUBSCRIBES, request)
    if _well_formed(code):
        await subscribers.unsubscribe(session, code)
        await session.commit()
    return Received(message=UNSUBSCRIBED)


@router.get("/slides/", response_model=list[SlideRead])
async def slides(session: SessionDep):
    """The published carousel slides, in order."""
    return await home.published(session, HeroSlide)


@router.get("/issues/", response_model=list[IssueRead])
async def issues(session: SessionDep):
    """The published agenda issues, in order."""
    return await home.published(session, AgendaIssue)


@router.get("/issues/{issue_id}/", response_model=IssueRead)
async def issue(issue_id: uuid.UUID, session: SessionDep):
    return await home.published_issue(session, issue_id)


@router.get("/documents/", response_model=list[DocumentRead])
async def documents(session: SessionDep):
    """The published documents, in order."""
    return await home.published(session, Document)


@router.get("/videos/", response_model=list[VideoRead])
async def videos(session: SessionDep):
    """The published videos for the homepage's Watch row, in order."""
    return await home.published(session, Video)
