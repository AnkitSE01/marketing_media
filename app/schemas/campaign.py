from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class EmailCampaignCreate(BaseModel):
    company_profile_id: int
    name: str = Field(min_length=1, max_length=255)
    region_filter: str | None = None
    industry_filter: str | None = None
    lead_keywords: str | None = None
    user_smtp_id: int | None = None


class EmailCampaignUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    region_filter: str | None = None
    industry_filter: str | None = None
    lead_keywords: str | None = None
    user_smtp_id: int | None = None


class EmailCampaignOut(BaseModel):
    id: int
    user_id: int
    company_profile_id: int
    user_smtp_id: int | None
    name: str
    status: str
    region_filter: str | None
    industry_filter: str | None
    lead_keywords: str | None
    research_json: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ResearchRequest(BaseModel):
    extra_context: str | None = None


class DiscoverLeadsRequest(BaseModel):
    region: str | None = None
    industry: str | None = None
    role_titles: str | None = None
    company_size: str | None = None
    count: int = Field(default=15, ge=1, le=50)


class LeadOut(BaseModel):
    id: int
    campaign_id: int
    email: EmailStr
    full_name: str | None
    company_name: str | None
    title: str | None
    region: str | None
    industry: str | None
    source: str | None
    selected_for_send: bool
    send_status: str
    last_error: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class LeadDraftOut(BaseModel):
    id: int
    lead_id: int
    subject: str
    body_html: str
    body_text: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class LeadWithDraftOut(LeadOut):
    draft: LeadDraftOut | None = None


class LeadSelectionUpdate(BaseModel):
    lead_ids: list[int]
    selected: bool


class SendSelectedResponse(BaseModel):
    queued: int
    message: str
