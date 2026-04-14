from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    company_profiles: Mapped[list["CompanyProfile"]] = relationship(
        "CompanyProfile", back_populates="owner", cascade="all, delete-orphan"
    )
    smtp_settings: Mapped[list["UserSmtpSettings"]] = relationship(
        "UserSmtpSettings", back_populates="user", cascade="all, delete-orphan"
    )
    campaigns: Mapped[list["EmailCampaign"]] = relationship(
        "EmailCampaign", back_populates="owner", cascade="all, delete-orphan"
    )
