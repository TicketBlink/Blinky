"""Add extracted knowledge text and processing metadata."""

from alembic import op
import sqlalchemy as sa

revision = "0002_document_extraction"
down_revision = "0001_knowledge_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_documents", sa.Column("processing_status", sa.String(20), nullable=False, server_default="pending"))
    op.add_column("knowledge_documents", sa.Column("extracted_text", sa.Text(), nullable=True))
    op.add_column("knowledge_documents", sa.Column("extracted_characters", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("knowledge_documents", sa.Column("extraction_error", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("knowledge_documents", "extraction_error")
    op.drop_column("knowledge_documents", "extracted_characters")
    op.drop_column("knowledge_documents", "extracted_text")
    op.drop_column("knowledge_documents", "processing_status")
