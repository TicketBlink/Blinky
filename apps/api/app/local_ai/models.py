from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LocalAIProfile(Base):
    __tablename__ = "local_ai_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    simulator_model: Mapped[str | None] = mapped_column(String(200), nullable=True)
    evaluator_model: Mapped[str | None] = mapped_column(String(200), nullable=True)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="ollama")
    openai_compatible_base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
