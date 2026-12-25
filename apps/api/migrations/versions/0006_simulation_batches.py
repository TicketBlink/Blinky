"""Add persistent simulation batches and run grouping."""

from alembic import op
import sqlalchemy as sa

revision = "0006_simulation_batches"
down_revision = "0005_local_ai_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "simulation_batches",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("requested_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.add_column("simulation_runs", sa.Column("batch_id", sa.String(length=36), nullable=True))
    op.create_foreign_key(
        "fk_simulation_runs_batch_id",
        "simulation_runs",
        "simulation_batches",
        ["batch_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_simulation_runs_batch_id", "simulation_runs", ["batch_id"])


def downgrade() -> None:
    op.drop_index("ix_simulation_runs_batch_id", table_name="simulation_runs")
    op.drop_constraint("fk_simulation_runs_batch_id", "simulation_runs", type_="foreignkey")
    op.drop_column("simulation_runs", "batch_id")
    op.drop_table("simulation_batches")
