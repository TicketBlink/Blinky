"""Create knowledge document metadata table."""
from alembic import op
import sqlalchemy as sa
revision = "0001_knowledge_documents"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_filename", sa.String(length=80), nullable=False, unique=True),
        sa.Column("media_type", sa.String(length=100), nullable=False),
        sa.Column("file_extension", sa.String(length=10), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_knowledge_documents_created_at", "knowledge_documents", ["created_at"])

def downgrade() -> None:
    op.drop_index("ix_knowledge_documents_created_at", table_name="knowledge_documents")
    op.drop_table("knowledge_documents")
