"""Persist separate local simulator and evaluator model selections."""

from alembic import op
import sqlalchemy as sa

revision = "0005_local_ai_profiles"
down_revision = "0004_scenarios_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "local_ai_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("simulator_model", sa.String(length=200), nullable=True),
        sa.Column("evaluator_model", sa.String(length=200), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("local_ai_profiles")
