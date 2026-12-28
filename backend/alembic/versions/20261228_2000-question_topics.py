"""What a website question is about, and the ward it came from.

Revision ID: question_topics
Revises: manager_work
Create Date: 2026-12-28 20:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "question_topics"
down_revision: str | None = "manager_work"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TOPICS = ("water", "roads", "health", "education", "jobs", "farming", "security", "other")
CHECK = "ck_inbox_items_inbox_topic"
WARD = "fk_inbox_items_ward_id_wards"


def upgrade() -> None:
    allowed = ", ".join(f"'{t}'" for t in TOPICS)
    with op.batch_alter_table("inbox_items") as batch:
        batch.add_column(sa.Column("topic", sa.String(length=20), nullable=True))
        batch.add_column(sa.Column("ward_id", sa.Uuid(), nullable=True))
        batch.create_check_constraint(op.f(CHECK), f"topic IN ({allowed})")
        batch.create_foreign_key(op.f(WARD), "wards", ["ward_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    with op.batch_alter_table("inbox_items") as batch:
        batch.drop_constraint(op.f(WARD), type_="foreignkey")
        batch.drop_constraint(op.f(CHECK), type_="check")
        batch.drop_column("ward_id")
        batch.drop_column("topic")
