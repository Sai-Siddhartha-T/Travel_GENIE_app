"""0005 trip guest access token

Adds the hashed guest access token used to bind trip/workflow endpoints to the
trip that created them. The raw token is returned only once at creation.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-05

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "trips",
        sa.Column("access_token_hash", sa.String(length=64), nullable=True),
    )
    op.create_unique_constraint(
        "uq_trips_access_token_hash", "trips", ["access_token_hash"]
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_trips_access_token_hash", "trips", type_="unique"
    )
    op.drop_column("trips", "access_token_hash")
