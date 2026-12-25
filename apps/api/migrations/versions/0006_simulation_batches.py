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
    # Batch mode must work with the bundled SQLite desktop database as well
    # as PostgreSQL. Alembic batch mode rebuilds SQLite tables safely.
    with op.batch_alter_table("simulation_runs") as batch:
        batch.add_column(sa.Column("batch_id", sa.String(length=36), nullable=True))
        batch.create_foreign_key(
            "fk_simulation_runs_batch_id",
            "simulation_batches",
            ["batch_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_simulation_runs_batch_id", ["batch_id"])


def downgrade() -> None:
    with op.batch_alter_table("simulation_runs") as batch:
        batch.drop_index("ix_simulation_runs_batch_id")
        batch.drop_constraint("fk_simulation_runs_batch_id", type_="foreignkey")
        batch.drop_column("batch_id")
    op.drop_table("simulation_batches")
