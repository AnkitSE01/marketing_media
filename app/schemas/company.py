from datetime import datetime

from pydantic import BaseModel, Field


class CompanyProfileBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    about: str | None = None
    products_services: str | None = None
    target_audience: str | None = None
    regions: str | None = None
    industry: str | None = None
    marketing_goals: str | None = None
    brand_voice: str | None = None
    website: str | None = None
    extra_notes: str | None = None


class CompanyProfileCreate(CompanyProfileBase):
    pass


class CompanyProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    about: str | None = None
    products_services: str | None = None
    target_audience: str | None = None
    regions: str | None = None
    industry: str | None = None
    marketing_goals: str | None = None
    brand_voice: str | None = None
    website: str | None = None
    extra_notes: str | None = None


class CompanyProfileOut(CompanyProfileBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
