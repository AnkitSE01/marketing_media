import csv
import io
import json
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.campaign import EmailCampaign, Lead, LeadEmailDraft
from app.models.company import CompanyProfile
from app.models.user import User
from app.schemas.campaign import (
    DiscoverLeadsRequest,
    EmailCampaignCreate,
    EmailCampaignOut,
    EmailCampaignUpdate,
    LeadOut,
    LeadSelectionUpdate,
    LeadWithDraftOut,
    ResearchRequest,
    SendSelectedResponse,
)
from app.services.campaign_send import resolve_smtp_for_campaign, send_selected_leads_sync
from app.services.marketing_ai import (
    draft_email_for_lead,
    draft_emails_batch_cursor,
    research_company_and_market,
    suggest_leads,
    use_cursor_cloud,
)

router = APIRouter()


def _company_context(company: CompanyProfile) -> str:
    parts = [
        f"Name: {company.name}",
        f"Website: {company.website or ''}",
        f"Industry: {company.industry or ''}",
        f"About: {company.about or ''}",
        f"Products/Services: {company.products_services or ''}",
        f"Target audience: {company.target_audience or ''}",
        f"Regions: {company.regions or ''}",
        f"Goals: {company.marketing_goals or ''}",
        f"Brand voice: {company.brand_voice or ''}",
        f"Notes: {company.extra_notes or ''}",
    ]
    return "\n".join(parts)


def _get_owned_campaign(db: Session, campaign_id: int, user_id: int) -> EmailCampaign:
    row = db.query(EmailCampaign).filter(EmailCampaign.id == campaign_id, EmailCampaign.user_id == user_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return row


@router.get("", response_model=list[EmailCampaignOut])
def list_campaigns(
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> list[EmailCampaign]:
    return db.query(EmailCampaign).filter(EmailCampaign.user_id == current.id).order_by(EmailCampaign.id.desc()).all()


@router.post("", response_model=EmailCampaignOut, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: EmailCampaignCreate,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> EmailCampaign:
    company = (
        db.query(CompanyProfile)
        .filter(CompanyProfile.id == payload.company_profile_id, CompanyProfile.user_id == current.id)
        .first()
    )
    if not company:
        raise HTTPException(status_code=400, detail="Invalid company profile")
    if payload.user_smtp_id:
        from app.models.smtp import UserSmtpSettings

        smtp = (
            db.query(UserSmtpSettings)
            .filter(UserSmtpSettings.id == payload.user_smtp_id, UserSmtpSettings.user_id == current.id)
            .first()
        )
        if not smtp:
            raise HTTPException(status_code=400, detail="Invalid SMTP profile")
    row = EmailCampaign(
        user_id=current.id,
        company_profile_id=payload.company_profile_id,
        user_smtp_id=payload.user_smtp_id,
        name=payload.name,
        region_filter=payload.region_filter,
        industry_filter=payload.industry_filter,
        lead_keywords=payload.lead_keywords,
        status="draft",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/{campaign_id}", response_model=EmailCampaignOut)
def get_campaign(
    campaign_id: int,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> EmailCampaign:
    return _get_owned_campaign(db, campaign_id, current.id)


@router.patch("/{campaign_id}", response_model=EmailCampaignOut)
def update_campaign(
    campaign_id: int,
    payload: EmailCampaignUpdate,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> EmailCampaign:
    row = _get_owned_campaign(db, campaign_id, current.id)
    data = payload.model_dump(exclude_unset=True)
    if "user_smtp_id" in data and data["user_smtp_id"] is not None:
        from app.models.smtp import UserSmtpSettings

        smtp = (
            db.query(UserSmtpSettings)
            .filter(UserSmtpSettings.id == data["user_smtp_id"], UserSmtpSettings.user_id == current.id)
            .first()
        )
        if not smtp:
            raise HTTPException(status_code=400, detail="Invalid SMTP profile")
    for k, v in data.items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return row


@router.post("/{campaign_id}/research", response_model=EmailCampaignOut)
async def run_research(
    campaign_id: int,
    payload: ResearchRequest,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> EmailCampaign:
    settings = get_settings()
    campaign = _get_owned_campaign(db, campaign_id, current.id)
    company = (
        db.query(CompanyProfile)
        .filter(CompanyProfile.id == campaign.company_profile_id, CompanyProfile.user_id == current.id)
        .first()
    )
    if not company:
        raise HTTPException(status_code=400, detail="Company profile missing")
    try:
        research = await research_company_and_market(settings, _company_context(company), payload.extra_context)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc
    campaign.research_json = json.dumps(research, ensure_ascii=False)
    campaign.status = "researched"
    db.commit()
    db.refresh(campaign)
    return campaign


@router.post("/{campaign_id}/discover-leads", response_model=list[LeadOut])
async def discover_leads(
    campaign_id: int,
    payload: DiscoverLeadsRequest,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> list[Lead]:
    settings = get_settings()
    campaign = _get_owned_campaign(db, campaign_id, current.id)
    if not campaign.research_json:
        raise HTTPException(status_code=400, detail="Run research before discovering leads")
    company = (
        db.query(CompanyProfile)
        .filter(CompanyProfile.id == campaign.company_profile_id, CompanyProfile.user_id == current.id)
        .first()
    )
    if not company:
        raise HTTPException(status_code=400, detail="Company profile missing")
    campaign.region_filter = payload.region or campaign.region_filter
    campaign.industry_filter = payload.industry or campaign.industry_filter
    try:
        suggested = await suggest_leads(
            settings,
            _company_context(company),
            campaign.research_json,
            payload.region,
            payload.industry,
            payload.role_titles,
            payload.company_size,
            payload.count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc

    existing_emails = {e[0] for e in db.query(Lead.email).filter(Lead.campaign_id == campaign.id).all()}
    created: list[Lead] = []
    for item in suggested:
        email = str(item.get("email", "")).strip().lower()
        if not email or email in existing_emails:
            continue
        lead = Lead(
            campaign_id=campaign.id,
            email=email,
            full_name=item.get("full_name"),
            company_name=item.get("company_name"),
            title=item.get("title"),
            region=item.get("region") or payload.region,
            industry=item.get("industry") or payload.industry,
            source="ai_suggested",
        )
        db.add(lead)
        created.append(lead)
        existing_emails.add(email)
    campaign.status = "leads_ready"
    db.commit()
    for lead in created:
        db.refresh(lead)
    return created


@router.post("/{campaign_id}/leads/import-csv", response_model=list[LeadOut])
def import_leads_csv(
    campaign_id: int,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
    file: UploadFile = File(...),
) -> list[Lead]:
    campaign = _get_owned_campaign(db, campaign_id, current.id)
    raw = file.file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8") from exc
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = reader.fieldnames or []
    fieldmap = {h.strip().lower(): h for h in fieldnames if h}
    if "email" not in fieldmap:
        raise HTTPException(status_code=400, detail="CSV must include an 'email' column")

    def col(row: dict, *names: str) -> str | None:
        for n in names:
            key = fieldmap.get(n)
            if key and row.get(key):
                return str(row[key]).strip()
        return None

    existing = {e[0] for e in db.query(Lead.email).filter(Lead.campaign_id == campaign.id).all()}
    created: list[Lead] = []
    for row in reader:
        email = col(row, "email")
        if not email:
            continue
        email = email.lower()
        if email in existing:
            continue
        lead = Lead(
            campaign_id=campaign.id,
            email=email,
            full_name=col(row, "full_name", "name"),
            company_name=col(row, "company", "company_name"),
            title=col(row, "title", "job_title"),
            region=col(row, "region", "location"),
            industry=col(row, "industry"),
            source="csv_import",
        )
        db.add(lead)
        created.append(lead)
        existing.add(email)
    if created:
        campaign.status = "leads_ready"
    db.commit()
    for lead in created:
        db.refresh(lead)
    return created


@router.get("/{campaign_id}/leads", response_model=list[LeadWithDraftOut])
def list_leads(
    campaign_id: int,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> list[Lead]:
    _get_owned_campaign(db, campaign_id, current.id)
    leads = (
        db.query(Lead)
        .options(joinedload(Lead.draft))
        .filter(Lead.campaign_id == campaign_id)
        .order_by(Lead.id.asc())
        .all()
    )
    return leads


@router.post("/{campaign_id}/generate-lead-emails", response_model=list[LeadWithDraftOut])
async def generate_lead_emails(
    campaign_id: int,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
    force: bool = Query(False),
) -> list[Lead]:
    settings = get_settings()
    campaign = _get_owned_campaign(db, campaign_id, current.id)
    if not campaign.research_json:
        raise HTTPException(status_code=400, detail="Run research before generating emails")
    company = (
        db.query(CompanyProfile)
        .filter(CompanyProfile.id == campaign.company_profile_id, CompanyProfile.user_id == current.id)
        .first()
    )
    if not company:
        raise HTTPException(status_code=400, detail="Company profile missing")
    leads = db.query(Lead).filter(Lead.campaign_id == campaign.id).all()
    if not leads:
        raise HTTPException(status_code=400, detail="No leads on this campaign")

    def _apply_draft(lead: Lead, draft_data: dict, existing: LeadEmailDraft | None) -> None:
        if existing:
            existing.subject = draft_data["subject"]
            existing.body_html = draft_data["body_html"]
            existing.body_text = draft_data["body_text"]
        else:
            db.add(
                LeadEmailDraft(
                    lead_id=lead.id,
                    subject=draft_data["subject"],
                    body_html=draft_data["body_html"],
                    body_text=draft_data["body_text"],
                )
            )

    if use_cursor_cloud(settings):
        targets: list[Lead] = []
        for lead in leads:
            existing = db.query(LeadEmailDraft).filter(LeadEmailDraft.lead_id == lead.id).first()
            if existing and not force:
                continue
            targets.append(lead)
        if targets:
            try:
                batch = await draft_emails_batch_cursor(
                    settings, _company_context(company), campaign.research_json, targets
                )
            except ValueError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc
            missing = [lead.id for lead in targets if lead.id not in batch]
            if missing:
                raise HTTPException(
                    status_code=502,
                    detail=f"Cursor batch did not return drafts for lead_id(s): {missing}. Check agent output JSON shape.",
                )
            for lead in targets:
                existing = db.query(LeadEmailDraft).filter(LeadEmailDraft.lead_id == lead.id).first()
                _apply_draft(lead, batch[lead.id], existing)
    else:
        for lead in leads:
            existing = db.query(LeadEmailDraft).filter(LeadEmailDraft.lead_id == lead.id).first()
            if existing and not force:
                continue
            lead_dict = {
                "email": lead.email,
                "full_name": lead.full_name,
                "company_name": lead.company_name,
                "title": lead.title,
                "region": lead.region,
                "industry": lead.industry,
            }
            try:
                draft_data = await draft_email_for_lead(
                    settings, _company_context(company), campaign.research_json, lead_dict
                )
            except ValueError as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc
            _apply_draft(lead, draft_data, existing)
    campaign.status = "emails_ready"
    db.commit()
    return (
        db.query(Lead)
        .options(joinedload(Lead.draft))
        .filter(Lead.campaign_id == campaign.id)
        .order_by(Lead.id.asc())
        .all()
    )


@router.patch("/{campaign_id}/lead-selection", response_model=list[LeadOut])
def update_lead_selection(
    campaign_id: int,
    payload: LeadSelectionUpdate,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> list[Lead]:
    _get_owned_campaign(db, campaign_id, current.id)
    ids = set(payload.lead_ids)
    leads = db.query(Lead).filter(Lead.campaign_id == campaign_id, Lead.id.in_(ids)).all()
    if len(leads) != len(ids):
        raise HTTPException(status_code=400, detail="Some lead IDs are invalid for this campaign")
    for lead in leads:
        lead.selected_for_send = payload.selected
    db.commit()
    return leads


@router.post("/{campaign_id}/send-selected", response_model=SendSelectedResponse)
def send_selected(
    campaign_id: int,
    background_tasks: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
    current: Annotated[User, Depends(get_current_user)],
) -> SendSelectedResponse:
    settings = get_settings()
    campaign = _get_owned_campaign(db, campaign_id, current.id)
    cfg = resolve_smtp_for_campaign(db, campaign, settings)
    if cfg is None:
        raise HTTPException(
            status_code=400,
            detail="No SMTP available. Configure platform SMTP in environment or add your own SMTP profile and attach it to the campaign.",
        )
    count = (
        db.query(Lead)
        .filter(
            Lead.campaign_id == campaign.id,
            Lead.selected_for_send.is_(True),
        )
        .count()
    )
    if count == 0:
        raise HTTPException(status_code=400, detail="No leads selected for send")
    drafts = (
        db.query(LeadEmailDraft)
        .join(Lead, LeadEmailDraft.lead_id == Lead.id)
        .filter(Lead.campaign_id == campaign.id, Lead.selected_for_send.is_(True))
        .count()
    )
    if drafts < count:
        raise HTTPException(status_code=400, detail="Some selected leads are missing generated emails")
    background_tasks.add_task(send_selected_leads_sync, campaign.id, current.id)
    return SendSelectedResponse(queued=count, message="Send job queued. Refresh leads after a few seconds for delivery status.")
