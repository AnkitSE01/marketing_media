import logging

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.campaign import EmailCampaign, Lead, LeadEmailDraft
from app.models.smtp import UserSmtpSettings
from app.services.mailer import platform_smtp_config, send_email_sync, user_smtp_to_config

logger = logging.getLogger(__name__)


def resolve_smtp_for_campaign(db: Session, campaign: EmailCampaign, settings: Settings):
    if campaign.user_smtp_id:
        row = (
            db.query(UserSmtpSettings)
            .filter(UserSmtpSettings.id == campaign.user_smtp_id, UserSmtpSettings.user_id == campaign.user_id)
            .first()
        )
        if row:
            return user_smtp_to_config(row, settings.secret_key)
    return platform_smtp_config(settings)


def send_selected_leads_sync(campaign_id: int, user_id: int) -> None:
    """Runs in a background thread / task with its own DB session."""
    from app.db.session import SessionLocal

    settings = get_settings()
    db = SessionLocal()
    try:
        campaign = (
            db.query(EmailCampaign)
            .filter(EmailCampaign.id == campaign_id, EmailCampaign.user_id == user_id)
            .first()
        )
        if not campaign:
            logger.warning("send_selected: campaign %s not found", campaign_id)
            return
        cfg = resolve_smtp_for_campaign(db, campaign, settings)
        if cfg is None:
            logger.error("send_selected: no SMTP configured for campaign %s", campaign_id)
            campaign.status = "emails_ready"
            db.commit()
            return

        campaign.status = "sending"
        db.commit()

        leads = (
            db.query(Lead)
            .filter(
                Lead.campaign_id == campaign.id,
                Lead.selected_for_send.is_(True),
            )
            .all()
        )
        for lead in leads:
            draft = db.query(LeadEmailDraft).filter(LeadEmailDraft.lead_id == lead.id).first()
            if not draft:
                lead.last_error = "No draft"
                lead.send_status = "failed"
                continue
            if lead.send_status == "sent":
                continue
            try:
                send_email_sync(cfg, lead.email, draft.subject, draft.body_html, draft.body_text, settings=settings)
                lead.send_status = "sent"
                lead.last_error = None
            except Exception as exc:  # noqa: BLE001
                logger.exception("Failed sending to %s", lead.email)
                lead.send_status = "failed"
                lead.last_error = str(exc)[:2000]
            db.commit()

        campaign.status = "completed"
        db.commit()
    finally:
        db.close()
