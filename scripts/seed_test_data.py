#!/usr/bin/env python3
"""Idempotent seed: demo user, company, campaign, leads, and drafts.

Run from backend/:
  PYTHONPATH=. python scripts/seed_test_data.py

Login: seed.demo@deweagle.com / SeedDemo123!
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow running as script without installing package
_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.campaign import EmailCampaign, Lead, LeadEmailDraft  # noqa: E402
from app.models.company import CompanyProfile  # noqa: E402
from app.models.user import User  # noqa: E402

SEED_EMAIL = "seed.demo@deweagle.com"
SEED_PASSWORD = "SeedDemo123!"
COMPANY_NAME = "SEED — DewEagle Demo Co"
CAMPAIGN_NAME = "SEED — Demo Email Campaign"

SEED_RESEARCH = {
    "executive_summary": "Synthetic research row for local testing (no Gemini call required).",
    "positioning_angles": ["Speed to value", "Transparent pricing", "Human support"],
    "audience_segments": ["SMB owners", "Marketing leads"],
    "category_trends": ["Consolidation of tooling", "AI-assisted copy with human review"],
    "messaging_hooks": ["Cut setup time", "Fewer tools to manage"],
    "compliance_notes": "Test data only; obtain consent before real sends.",
    "suggested_outreach_sequence": [{"step": 1, "channel": "email", "goal": "Book intro call"}],
}


def main() -> None:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == SEED_EMAIL).first()
        if not user:
            user = User(
                email=SEED_EMAIL,
                hashed_password=hash_password(SEED_PASSWORD),
                full_name="Seed Demo User",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"Created user {SEED_EMAIL}")
        else:
            print(f"User already exists: {SEED_EMAIL}")

        company = (
            db.query(CompanyProfile)
            .filter(CompanyProfile.user_id == user.id, CompanyProfile.name == COMPANY_NAME)
            .first()
        )
        if not company:
            company = CompanyProfile(
                user_id=user.id,
                name=COMPANY_NAME,
                about="We help teams launch coordinated email programs with guardrails and analytics.",
                products_services="Campaign builder, AI research assistant, lead workspace, SMTP routing.",
                target_audience="B2B marketing managers at 20–500 employee companies.",
                regions="North America, UK",
                industry="Marketing technology",
                marketing_goals="Increase qualified meetings from outbound; shorten time-to-first-send.",
                brand_voice="Clear, confident, never hypey.",
                website="https://example.com",
                extra_notes="[SEED_DATA]",
            )
            db.add(company)
            db.commit()
            db.refresh(company)
            print(f"Created company {COMPANY_NAME}")
        else:
            print(f"Company already exists: {COMPANY_NAME}")

        campaign = (
            db.query(EmailCampaign)
            .filter(EmailCampaign.user_id == user.id, EmailCampaign.name == CAMPAIGN_NAME)
            .first()
        )
        if not campaign:
            campaign = EmailCampaign(
                user_id=user.id,
                company_profile_id=company.id,
                name=CAMPAIGN_NAME,
                status="emails_ready",
                region_filter="US-East",
                industry_filter="SaaS",
                lead_keywords="marketing director",
                research_json=json.dumps(SEED_RESEARCH, ensure_ascii=False),
            )
            db.add(campaign)
            db.commit()
            db.refresh(campaign)
            print(f"Created campaign {CAMPAIGN_NAME}")
        else:
            if not campaign.research_json:
                campaign.research_json = json.dumps(SEED_RESEARCH, ensure_ascii=False)
                campaign.status = "emails_ready"
                db.commit()
            print(f"Campaign already exists: {CAMPAIGN_NAME}")

        seed_leads: list[dict] = [
            {
                "email": "prospect.alfa@example.com",
                "full_name": "Alex Alfa",
                "company_name": "Example Labs",
                "title": "Head of Marketing",
                "region": "New York",
                "industry": "SaaS",
            },
            {
                "email": "prospect.bravo@example.com",
                "full_name": "Blair Bravo",
                "company_name": "Sample Co",
                "title": "Growth Lead",
                "region": "Texas",
                "industry": "E-commerce",
            },
            {
                "email": "prospect.charlie@example.com",
                "full_name": "Casey Charlie",
                "company_name": "Demo Industries",
                "title": "CMO",
                "region": "California",
                "industry": "FinTech",
            },
        ]

        for spec in seed_leads:
            lead = (
                db.query(Lead)
                .filter(Lead.campaign_id == campaign.id, Lead.email == spec["email"])
                .first()
            )
            if lead:
                continue
            lead = Lead(
                campaign_id=campaign.id,
                email=spec["email"],
                full_name=spec["full_name"],
                company_name=spec["company_name"],
                title=spec["title"],
                region=spec["region"],
                industry=spec["industry"],
                source="seed_data",
                selected_for_send=False,
            )
            db.add(lead)
            db.commit()
            db.refresh(lead)
            subj = f"Quick idea for {spec['company_name']}"
            html = (
                f"<p>[SEED DATA] Hi {spec['full_name']},</p>"
                "<p>This is a canned draft for UI testing. Replace with AI-generated content in a real campaign.</p>"
                "<p>— DewEagle seed</p>"
            )
            db.add(LeadEmailDraft(lead_id=lead.id, subject=subj, body_html=html, body_text="[SEED DATA] Demo plain text."))
            db.commit()
            print(f"  Added lead {spec['email']}")

        print("Done. Use APP_MODE=test so sends go to no-reply@deweagle.com.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
