from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import LongText


class EmailCampaign(Base):
    __tablename__ = "email_campaigns"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    company_profile_id: Mapped[int] = mapped_column(ForeignKey("company_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    user_smtp_id: Mapped[int | None] = mapped_column(ForeignKey("user_smtp_settings.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(64),
        default="draft",
        nullable=False,
    )  # draft, researched, leads_ready, emails_ready, sending, completed
    region_filter: Mapped[str | None] = mapped_column(Text, nullable=True)
    industry_filter: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lead_keywords: Mapped[str | None] = mapped_column(Text, nullable=True)
    research_json: Mapped[str | None] = mapped_column(LongText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    owner: Mapped["User"] = relationship("User", back_populates="campaigns")
    company_profile: Mapped["CompanyProfile"] = relationship("CompanyProfile", back_populates="campaigns")
    smtp_override: Mapped["UserSmtpSettings | None"] = relationship("UserSmtpSettings")
    leads: Mapped[list["Lead"]] = relationship("Lead", back_populates="campaign", cascade="all, delete-orphan")


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("email_campaigns.id", ondelete="CASCADE"), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    region: Mapped[str | None] = mapped_column(String(128), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)  # ai_suggested, csv_import, manual
    selected_for_send: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    send_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending, sent, failed
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    campaign: Mapped["EmailCampaign"] = relationship("EmailCampaign", back_populates="leads")
    draft: Mapped["LeadEmailDraft | None"] = relationship(
        "LeadEmailDraft", back_populates="lead", uselist=False, cascade="all, delete-orphan"
    )


class LeadEmailDraft(Base):
    __tablename__ = "lead_email_drafts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), unique=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(512), nullable=False)
    body_html: Mapped[str] = mapped_column(LongText, nullable=False)
    body_text: Mapped[str | None] = mapped_column(LongText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    lead: Mapped["Lead"] = relationship("Lead", back_populates="draft")
