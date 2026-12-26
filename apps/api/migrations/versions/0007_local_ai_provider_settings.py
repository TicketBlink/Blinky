"""Add provider selection for OpenAI-compatible local runtimes."""

from alembic import op
import sqlalchemy as sa

revision = "0007_local_ai_provider_settings"
down_revision = "0006_simulation_batches"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("local_ai_profiles") as batch:
        batch.add_column(sa.Column("provider", sa.String(length=40), nullable=False, server_default="ollama"))
        batch.add_column(sa.Column("openai_compatible_base_url", sa.String(length=500), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("local_ai_profiles") as batch:
        batch.drop_column("openai_compatible_base_url")
        batch.drop_column("provider")
