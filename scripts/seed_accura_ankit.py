#!/usr/bin/env python3
"""Ensure user ankit@email.com exists and has Accura DataVision company profile.

Run from backend/:
  PYTHONPATH=. python scripts/seed_accura_ankit.py

If the user is created here, default password is AccuraAnkit2026! — change it after first login.
"""

from __future__ import annotations

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.company import CompanyProfile  # noqa: E402
from app.models.user import User  # noqa: E402

USER_EMAIL = "ankit@email.com"
NEW_USER_PASSWORD = "AccuraAnkit2026!"
COMPANY_NAME = "Accura DataVision"

ABOUT = """Accura DataVision is an AI-powered traffic intelligence and data analytics platform. It delivers high-accuracy vehicle and pedestrian insights using advanced computer vision and automation.

The platform helps governments, consultants, and enterprises make data-driven decisions for traffic planning, urban development, and infrastructure optimization."""

PRODUCTS = """What the platform automates (end-to-end traffic survey and analysis):

• Vehicle counting and classification — detects and categorizes cars, bikes, trucks, buses, and other classes.
• Pedestrian movement tracking — crossing patterns, density, and behavior insights.
• Turning movement counts (TMC) — directional flow at intersections (left, right, straight).
• Real-time and recorded video analysis — CCTV, drone footage, and uploaded videos.
• High-accuracy AI models — fewer manual errors, higher operational efficiency.

Key product capabilities:

• Automated processing — minimal manual counting.
• Multi-source input — CCTV, drones, mobile cameras.
• Location-based insights — junction-level analytics (e.g. TMC1, TMC2).
• Interactive dashboards — graphs, reports, exports.
• Scalable and global-ready — deployments in regions such as UAE, US, and beyond.
• Enterprise-grade security — safe handling; compliance-oriented design."""

AUDIENCE = """Primary audiences:

• Government and smart city authorities
• Traffic and transport consultants
• Infrastructure and construction companies
• Urban planning agencies
• Research organizations

These buyers need defensible, consistent traffic and pedestrian data for planning, safety, and investment decisions."""

REGIONS = "International — UAE, United States, and other global deployments."

INDUSTRY = "AI traffic intelligence & transportation analytics"

GOALS = """Typical use cases and growth goals:

• Smart city and mobility programs
• Traffic impact assessments (TIA)
• Highway and intersection analysis
• Pedestrian safety studies
• Urban planning and infrastructure development

Value narrative: save roughly 80–90% of time versus manual surveys; consistent, less biased data; robust performance in complex real-world conditions (weather, density); faster decisions for authorities and consultants."""

VOICE = "Professional, evidence-led, and outcome-focused — emphasize accuracy, automation, and trust for public-sector and enterprise stakeholders."

WEBSITE = ""  # add when available

EXTRA = """Positioning highlights:

• Why Accura DataVision — saves 80–90% time vs manual surveys; consistent unbiased data; works in demanding real-world conditions; accelerates decisions for authorities and consultants.
• Differentiators — full automation pipeline, multi-modal sensing, junction-level TMC, enterprise security."""


def main() -> None:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == USER_EMAIL.lower()).first()
        if not user:
            user = User(
                email=USER_EMAIL.lower(),
                hashed_password=hash_password(NEW_USER_PASSWORD),
                full_name="Ankit",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"Created user {USER_EMAIL} (temporary password: {NEW_USER_PASSWORD})")
        else:
            print(f"User already exists: {USER_EMAIL}")

        company = (
            db.query(CompanyProfile)
            .filter(CompanyProfile.user_id == user.id, CompanyProfile.name == COMPANY_NAME)
            .first()
        )
        payload = dict(
            about=ABOUT,
            products_services=PRODUCTS,
            target_audience=AUDIENCE,
            regions=REGIONS,
            industry=INDUSTRY,
            marketing_goals=GOALS,
            brand_voice=VOICE,
            website=WEBSITE or None,
            extra_notes=EXTRA,
        )
        if company:
            for k, v in payload.items():
                setattr(company, k, v)
            db.commit()
            print(f"Updated company profile: {COMPANY_NAME}")
        else:
            company = CompanyProfile(user_id=user.id, name=COMPANY_NAME, **payload)
            db.add(company)
            db.commit()
            print(f"Created company profile: {COMPANY_NAME}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
