"""Add scenario library and isolated simulation run records."""
from alembic import op
import sqlalchemy as sa

revision = "0004_scenarios_runs"
down_revision = "0003_knowledge_chunks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "test_scenarios",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("customer_goal", sa.Text(), nullable=False),
        sa.Column("opening_message", sa.Text(), nullable=False),
        sa.Column("expected_behavior", sa.Text(), nullable=False),
        sa.Column("source_document_id", sa.String(length=36), sa.ForeignKey("knowledge_documents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_chunk_id", sa.String(length=36), sa.ForeignKey("knowledge_chunks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("origin", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_test_scenarios_source_document_id", "test_scenarios", ["source_document_id"])
    op.create_index("ix_test_scenarios_source_chunk_id", "test_scenarios", ["source_chunk_id"])
    op.create_table(
        "simulation_runs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("scenario_id", sa.String(length=36), sa.ForeignKey("test_scenarios.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("execution_mode", sa.String(length=30), nullable=False),
        sa.Column("transcript_json", sa.Text(), nullable=False),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_simulation_runs_scenario_id", "simulation_runs", ["scenario_id"])


def downgrade() -> None:
    op.drop_index("ix_simulation_runs_scenario_id", table_name="simulation_runs")
    op.drop_table("simulation_runs")
    op.drop_index("ix_test_scenarios_source_chunk_id", table_name="test_scenarios")
    op.drop_index("ix_test_scenarios_source_document_id", table_name="test_scenarios")
    op.drop_table("test_scenarios")
