"""Fixtures: an in-memory database from the models, the app on it, and a seeded campaign."""

import os
import secrets
import weakref
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

import aiosqlite
import httpx
import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

# TEST_POSTGRES=1 runs the suite on a throwaway database on the local Postgres in backend/.env.
POSTGRES = os.environ.get("TEST_POSTGRES") == "1"
os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))
# Overrides a developer's .env, so the suite always exercises the generated password.
os.environ["DEFAULT_USER_PASSWORD"] = ""
# Overrides a developer's .env, so no test can reach a real database.
os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
# Overrides a developer's .env, so no test can text, charge, pay out or open a call for real.
OFFLINE_SERVICES = {
    "SMS_PROVIDER": "console",
    "AT_USERNAME": "",
    "AT_API_KEY": "",
    "SOZURI_API_KEY": "",
    "EMAIL_PROVIDER": "practice",
    "PAYSTACK_SECRET_KEY": "",
    "PAYSTACK_WEBHOOK_SECRET": "",
    "PAYIN_PROVIDER": "practice",
    "PAYOUT_PROVIDER": "practice",
    "LIVEKIT_URL": "",
    "LIVEKIT_API_KEY": "",
    "LIVEKIT_API_SECRET": "",
}
os.environ.update(OFFLINE_SERVICES)

from backend.models import Base  # noqa: E402

if TYPE_CHECKING:
    from backend.models import (
        Campaign,
        Constituency,
        County,
        Mobilizer,
        RegistrationCentre,
        User,
        Ward,
    )


_sqlite_connections: "weakref.WeakKeyDictionary[aiosqlite.Connection, str]" = (
    weakref.WeakKeyDictionary()
)
_opening_test = [""]
_open_connection = aiosqlite.Connection.__init__


def _tracked_init(self: aiosqlite.Connection, *args: object, **kwargs: object) -> None:
    _open_connection(self, *args, **kwargs)
    _sqlite_connections[self] = _opening_test[0]


aiosqlite.Connection.__init__ = _tracked_init


def pytest_runtest_setup(item: pytest.Item) -> None:
    _opening_test[0] = item.nodeid


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item: pytest.Item, nextitem: pytest.Item | None) -> Iterator[None]:
    """Fails a test that leaves a SQLite connection open after its fixtures are torn down."""
    result = yield
    left_open = [
        c
        for c, test in list(_sqlite_connections.items())
        if test == item.nodeid and c._connection is not None
    ]
    assert not left_open, f"{item.nodeid} left {len(left_open)} SQLite connection(s) open"
    return result


@pytest.fixture(autouse=True)
def fresh_rate_limits() -> None:
    """Each test starts with the public pages' allowances unused and an empty outbox."""
    from backend.api.routers import (
        aspirant_site,
        auth,
        join,
        pay,
        team_signup,
        volunteer_withdraw,
        website,
    )
    from backend.services.email import PracticeEmailProvider

    PracticeEmailProvider.outbox.clear()

    auth.TRIES._hits.clear()
    auth.RESETS_PER_CLIENT._hits.clear()
    auth.RESETS_PER_ADDRESS._hits.clear()
    auth.CLAIMS._hits.clear()
    team_signup.SIGNUPS._hits.clear()
    aspirant_site.SIGNUPS._hits.clear()
    volunteer_withdraw.WITHDRAWALS._hits.clear()
    join.SIGNUPS._hits.clear()
    join.WITHDRAWALS._hits.clear()
    website.SUBSCRIBES._hits.clear()
    website.UNSUBSCRIBES._hits.clear()
    website.QUESTIONS._hits.clear()
    pay.STARTS._hits.clear()


@pytest.fixture(autouse=True, scope="session")
def cheap_password_hashing() -> Iterator[None]:
    """Hash with minimal Argon2 cost; the real parameters are checked in test_security.py."""
    from argon2 import PasswordHasher

    import backend.security as security

    real = security._hasher
    security._hasher = PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1)
    yield
    security._hasher = real


@pytest.fixture
def fresh_settings() -> Iterator[None]:
    """Re-read the environment either side of the test."""
    from backend.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def enforce_foreign_keys(engine: AsyncEngine) -> AsyncEngine:
    """Turn on SQLite's foreign keys for every connection the engine opens."""

    @event.listens_for(engine.sync_engine, "connect")
    def _on(dbapi_connection, _record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


@asynccontextmanager
async def app_client(session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    """The real app, set up, serving every request from this session."""
    from backend.api.deps import get_set_up, get_today
    from backend.db.session import get_session, get_session_factory
    from backend.main import app
    from tests.factories import TEST_TODAY

    async def _use_it() -> AsyncIterator[AsyncSession]:
        yield session

    @asynccontextmanager
    async def _open_it() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = _use_it
    app.dependency_overrides[get_session_factory] = lambda: _open_it
    app.dependency_overrides[get_today] = lambda: TEST_TODAY
    app.dependency_overrides[get_set_up] = lambda: True
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


def revision_modules() -> list:
    """Every Alembic revision module, loaded, in file order."""
    import importlib.util
    from pathlib import Path

    modules = []
    for path in sorted((Path(__file__).parent.parent / "alembic" / "versions").glob("*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    return modules


def upgrade_head(connection) -> None:
    """Apply every revision on a synchronous connection."""
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    with Operations.context(MigrationContext.configure(connection)):
        for module in revision_modules():
            module.upgrade()


def postgres_url(database: str | None = None) -> str:
    """The local Postgres from backend/.env, on `database` or this run's throwaway database.

    Refuses any host but this machine, so the suite can never reach a deployed database.
    """
    from pathlib import Path

    from dotenv import dotenv_values
    from sqlalchemy.engine import URL

    env = dotenv_values(Path(__file__).parent.parent / ".env")
    if env.get("DB_HOST") not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError("TEST_POSTGRES needs DB_HOST in backend/.env to be this machine.")
    url = URL.create(
        "postgresql+asyncpg",
        username=env.get("DB_USER"),
        password=env.get("DB_PASSWORD"),
        host=env["DB_HOST"],
        port=int(env.get("DB_PORT") or 5432),
        database=database or f"{env.get('DB_NAME') or 'campaign_crm'}_pytest_{os.getpid()}",
    )
    return url.render_as_string(hide_password=False)


async def _migrated_postgres() -> None:
    """Recreate the test database and build it with the real migrations."""
    from sqlalchemy import text
    from sqlalchemy.engine import make_url

    name = make_url(postgres_url()).database
    admin = create_async_engine(postgres_url("postgres"), isolation_level="AUTOCOMMIT")
    async with admin.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await connection.execute(text(f'CREATE DATABASE "{name}"'))
    await admin.dispose()
    migrated = create_async_engine(postgres_url())
    async with migrated.begin() as connection:
        await connection.run_sync(upgrade_head)
    await migrated.dispose()


async def _drop_postgres() -> None:
    from sqlalchemy import text
    from sqlalchemy.engine import make_url

    name = make_url(postgres_url()).database
    admin = create_async_engine(postgres_url("postgres"), isolation_level="AUTOCOMMIT")
    async with admin.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    await admin.dispose()


@pytest.fixture(scope="session")
def postgres_database() -> Iterator[None]:
    """This run's migrated test database when TEST_POSTGRES=1, dropped when the run ends.

    Each run has its own database, so two runs at once never share one.
    """
    import asyncio

    if POSTGRES:
        asyncio.run(_migrated_postgres())
    yield
    if POSTGRES:
        asyncio.run(_drop_postgres())


@pytest.fixture
async def engine(postgres_database: None) -> AsyncIterator[AsyncEngine]:
    if POSTGRES:
        from sqlalchemy import text

        engine = create_async_engine(
            postgres_url(),
            connect_args={"server_settings": {"synchronous_commit": "off"}},
        )
        async with engine.begin() as connection:
            for table in reversed(Base.metadata.sorted_tables):
                await connection.execute(text(f'DELETE FROM "{table.name}"'))
    else:
        engine = enforce_foreign_keys(create_async_engine("sqlite+aiosqlite://"))
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    async with app_client(session) as http_client:
        yield http_client


@dataclass
class World:
    """One campaign with a candidate, manager and mobilizer, each signed in."""

    county: "County"
    constituency: "Constituency"
    ward: "Ward"
    other_ward: "Ward"
    centre: "RegistrationCentre"
    campaign: "Campaign"
    candidate: "User"
    manager: "User"
    mobilizer_user: "User"
    mobilizer: "Mobilizer"
    tokens: dict[str, str]

    def headers(self, role: str) -> dict[str, str]:
        return {"Authorization": f"Token {self.tokens[role]}"}


@pytest.fixture
async def world(session: AsyncSession, client: httpx.AsyncClient) -> World:
    """Roysambu MP: two wards, Zimmerman staffed by a mobilizer, targets built."""
    from backend.models import (
        Campaign,
        Constituency,
        County,
        Mobilizer,
        OfficeLevel,
        RegistrationCentre,
        UserRole,
        Ward,
    )
    from backend.services.accounts import add_member
    from backend.services.targets import generate_targets
    from tests.factories import make_user, sign_in

    county = County(
        name="Nairobi City",
        code="047",
        registered_voters=2_400_000,
        turnout_2022_pct=Decimal("60.00"),
    )
    constituency = Constituency(county=county, name="Roysambu", code="279")
    ward = Ward(constituency=constituency, name="Zimmerman", code="1393", registered_voters=30_701)
    other_ward = Ward(
        constituency=constituency, name="Githurai", code="1391", registered_voters=35_899
    )
    centre = RegistrationCentre(
        ward=ward, name="Zimmerman Primary", code="001", registered_voters=2_500
    )
    session.add_all([county, ward, other_ward, centre])
    await session.commit()

    candidate = await make_user(session, username="jane", role=UserRole.CANDIDATE)
    manager = await make_user(session, username="amina", role=UserRole.MANAGER)
    mobilizer_user = await make_user(session, username="juma", role=UserRole.MOBILIZER)

    campaign = Campaign(
        title="Jane for Roysambu",
        office_level=OfficeLevel.CONSTITUENCY,
        constituency_id=constituency.id,
    )
    session.add(campaign)
    await session.flush()
    for member in (candidate, manager, mobilizer_user):
        await add_member(session, campaign.id, member)
    await generate_targets(session, campaign)
    await session.commit()

    mobilizer = Mobilizer(
        campaign=campaign, ward=ward, full_name="Juma Otieno", user=mobilizer_user
    )
    session.add(mobilizer)
    await session.commit()

    return World(
        county=county,
        constituency=constituency,
        ward=ward,
        other_ward=other_ward,
        centre=centre,
        campaign=campaign,
        candidate=candidate,
        manager=manager,
        mobilizer_user=mobilizer_user,
        mobilizer=mobilizer,
        tokens={
            "candidate": await sign_in(client, "jane"),
            "manager": await sign_in(client, "amina"),
            "mobilizer": await sign_in(client, "juma"),
        },
    )


@pytest.fixture
async def admin_headers(session: AsyncSession, client: httpx.AsyncClient) -> dict[str, str]:
    """A signed-in superuser, `root`."""
    from backend.models import UserRole
    from tests.factories import auth, make_user, sign_in

    root = await make_user(session, username="root", role=UserRole.MANAGER)
    root.is_superuser = True
    await session.commit()
    return auth(await sign_in(client, "root"))


@pytest.fixture(autouse=True)
def _inside_the_sms_window(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bulk texts go out only 08:00 to 18:00 Nairobi time; tests run at 10:00 there."""
    from datetime import UTC, datetime

    monkeypatch.setattr(
        "backend.services.sms_queue.clock", lambda: datetime(2026, 11, 24, 7, 0, tzinfo=UTC)
    )
