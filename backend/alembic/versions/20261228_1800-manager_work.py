"""The inbox, notes on contacts, cash contributions and imported contacts. Volunteers nobody has
dealt with yet go into the inbox.

Revision ID: manager_work
Revises: post_slugs
Create Date: 2026-12-28 18:00:00

"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "manager_work"
down_revision: str | None = "post_slugs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Column, constraint, and the values before and after.
CHOICES = [
    ("payments_in", "method", "pay_in_method", ("stk", "manual"), "cash"),
    (
        "supporters",
        "consent_channel",
        "consent_channel",
        ("event_qr", "campaign_link", "mobilizer"),
        "import",
    ),
]

# The new table's text columns with nothing in them for a volunteer.
BLANK = ("name", "contact", "body", "consent_wording", "note")


def _enum_check(table: str, enum: str) -> str:
    """The name an enum's CHECK carries: prefixed under the models' naming convention, bare
    otherwise."""
    target = op.get_context().opts.get("target_metadata")
    named = getattr(target, "naming_convention", {}).get("ck")
    return op.f(f"ck_{table}_{enum}" if named else enum)


def _choices(table: str, column: str, name: str, values: tuple[str, ...]) -> None:
    allowed = ", ".join(f"'{v}'" for v in values)
    with op.batch_alter_table(table) as batch:
        batch.drop_constraint(_enum_check(table, name), type_="check")
        batch.create_check_constraint(_enum_check(table, name), f"{column} IN ({allowed})")


def upgrade() -> None:
    for table, column, name, values, added in CHOICES:
        _choices(table, column, name, (*values, added))
    with op.batch_alter_table("supporters") as batch:
        batch.add_column(sa.Column("notes", sa.Text(), server_default="", nullable=False))
    op.create_table(
        "inbox_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("contact", sa.String(length=254), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("consent_wording", sa.Text(), nullable=False),
        sa.Column("volunteer_id", sa.Uuid(), nullable=True),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "kind IN ('question', 'volunteer', 'text')", name=op.f("ck_inbox_items_inbox_kind")
        ),
        sa.CheckConstraint("status IN ('open', 'done')", name=op.f("ck_inbox_items_inbox_status")),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaigns.id"],
            name=op.f("fk_inbox_items_campaign_id_campaigns"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["volunteer_id"],
            ["volunteer_profiles.id"],
            name=op.f("fk_inbox_items_volunteer_id_volunteer_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name=op.f("fk_inbox_items_owner_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inbox_items")),
    )
    for column in ("campaign_id", "contact", "volunteer_id", "status"):
        op.create_index(op.f(f"ix_inbox_items_{column}"), "inbox_items", [column])
    if op.get_context().as_sql:
        return
    bind = op.get_bind()
    volunteers = sa.table(
        "volunteer_profiles",
        sa.column("id", sa.Uuid()),
        sa.column("campaign_id", sa.Uuid()),
        sa.column("status", sa.String()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    items = sa.table(
        "inbox_items",
        sa.column("id", sa.Uuid()),
        sa.column("campaign_id", sa.Uuid()),
        *(sa.column(c, sa.String()) for c in ("kind", "status", *BLANK)),
        sa.column("volunteer_id", sa.Uuid()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    waiting = bind.execute(
        sa.select(volunteers.c.id, volunteers.c.campaign_id, volunteers.c.created_at).where(
            volunteers.c.status == "interested"
        )
    ).all()
    for volunteer_id, campaign_id, created_at in waiting:
        bind.execute(
            items.insert().values(
                id=uuid.uuid4(),
                campaign_id=campaign_id,
                kind="volunteer",
                status="open",
                volunteer_id=volunteer_id,
                created_at=created_at,
                **dict.fromkeys(BLANK, ""),
            )
        )


def downgrade() -> None:
    op.drop_table("inbox_items")
    with op.batch_alter_table("supporters") as batch:
        batch.drop_column("notes")
    op.execute("UPDATE payments_in SET method = 'manual' WHERE method = 'cash'")
    op.execute("UPDATE supporters SET consent_channel = 'mobilizer' WHERE consent_channel = 'import'")
    for table, column, name, values, _ in CHOICES:
        _choices(table, column, name, values)
