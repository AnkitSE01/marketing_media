import json
from typing import Any

import google.generativeai as genai

from app.core.config import Settings
from app.services.json_utils import parse_json_block


def _configure(api_key: str) -> None:
    genai.configure(api_key=api_key)


def _model(settings: Settings) -> genai.GenerativeModel:
    if not settings.gemini_api_key:
        raise ValueError("GEMINI_API_KEY is not configured")
    _configure(settings.gemini_api_key)
    return genai.GenerativeModel(
        settings.gemini_model,
        generation_config={"response_mime_type": "application/json"},
    )


async def research_company_and_market(
    settings: Settings,
    company_context: str,
    extra_context: str | None = None,
) -> dict[str, Any]:
    model = _model(settings)
    extra = f"\nAdditional operator notes:\n{extra_context}\n" if extra_context else ""
    prompt = f"""You are a senior B2B marketing strategist. Given the company profile below, produce a structured JSON object with these keys:
- executive_summary: string
- positioning_angles: array of strings (3-6)
- audience_segments: array of strings
- category_trends: array of strings (what is changing in the market)
- messaging_hooks: array of strings (specific phrases/angles)
- compliance_notes: string (high-level reminders about consent, anti-spam, truthful claims — not legal advice)
- suggested_outreach_sequence: array of objects with keys step (int), channel (string), goal (string)

Company profile:
{company_context}
{extra}
Return ONLY valid JSON matching the structure above."""
    result = await model.generate_content_async(prompt)
    raw = result.text or "{}"
    data = parse_json_block(raw)
    if not isinstance(data, dict):
        raise ValueError("Unexpected research response shape")
    return data


async def suggest_leads(
    settings: Settings,
    company_context: str,
    research_json: str,
    region: str | None,
    industry: str | None,
    role_titles: str | None,
    company_size: str | None,
    count: int,
) -> list[dict[str, Any]]:
    model = _model(settings)
    prompt = f"""You help build outreach prospect lists for sales/marketing teams.

IMPORTANT:
- Return fictional but realistic-looking EXAMPLE prospects for workflow testing ONLY.
- Each object MUST include disclaimer: "This is a synthetic example for product testing. Replace with verified, consented contacts before real outreach."
- Use plausible company names and role titles aligned with the profile.
- Do NOT fabricate real people's names tied to real companies.

Company profile:
{company_context}

Prior research summary (JSON string, may be long):
{research_json[:12000]}

Filters:
- region: {region or "any"}
- industry: {industry or "any"}
- role_titles hint: {role_titles or "any"}
- company_size hint: {company_size or "any"}

Return a JSON array of exactly {count} objects with keys:
email (use example.com or example.org only), full_name, company_name, title, region, industry, notes, disclaimer
"""
    result = await model.generate_content_async(prompt)
    raw = result.text or "[]"
    data = parse_json_block(raw)
    if not isinstance(data, list):
        raise ValueError("Unexpected leads response shape")
    return data


async def draft_email_for_lead(
    settings: Settings,
    company_context: str,
    research_json: str,
    lead: dict[str, Any],
) -> dict[str, str]:
    model = _model(settings)
    prompt = f"""Write a concise, professional cold outreach email as HTML (single main section, no external images).

Rules:
- Personalize using lead fields only; no fabricated achievements.
- Clear single CTA (e.g. book a 15-min call).
- Honest subject line (no spam triggers like "FREE" all caps).
- Include a plain-text version in JSON as body_text (same content, no HTML).

Company:
{company_context}

Research (truncated):
{research_json[:8000]}

Lead JSON:
{json.dumps(lead, ensure_ascii=False)}

Return JSON object with keys: subject, body_html, body_text
"""
    result = await model.generate_content_async(prompt)
    raw = result.text or "{}"
    data = parse_json_block(raw)
    if not isinstance(data, dict):
        raise ValueError("Unexpected draft response shape")
    subject = str(data.get("subject", "Quick intro")).strip()
    body_html = str(data.get("body_html", "<p>Hello</p>")).strip()
    body_text = str(data.get("body_text", "")).strip() or None
    return {"subject": subject, "body_html": body_html, "body_text": body_text}
