from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import LongText


class CompanyProfile(Base):
    __tablename__ = "company_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    about: Mapped[str | None] = mapped_column(LongText, nullable=True)
    products_services: Mapped[str | None] = mapped_column(LongText, nullable=True)
    target_audience: Mapped[str | None] = mapped_column(LongText, nullable=True)
    regions: Mapped[str | None] = mapped_column(Text, nullable=True)  # comma-separated or notes
    industry: Mapped[str | None] = mapped_column(String(255), nullable=True)
    marketing_goals: Mapped[str | None] = mapped_column(LongText, nullable=True)
    brand_voice: Mapped[str | None] = mapped_column(Text, nullable=True)
    website: Mapped[str | None] = mapped_column(String(512), nullable=True)
    extra_notes: Mapped[str | None] = mapped_column(LongText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    owner: Mapped["User"] = relationship("User", back_populates="company_profiles")
    campaigns: Mapped[list["EmailCampaign"]] = relationship(
        "EmailCampaign", back_populates="company_profile", cascade="all, delete-orphan"
    )
