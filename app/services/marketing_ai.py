"""Marketing AI: switch between Gemini and Cursor Cloud Agents via AI_PROVIDER."""

from __future__ import annotations

import json
from typing import Any

from app.core.config import Settings
from app.models.campaign import Lead
from app.services import gemini
from app.services.cursor_agent_llm import run_cursor_agent_json


def use_cursor_cloud(settings: Settings) -> bool:
    """True only when AI_PROVIDER=cursor and repo + API key are set (Cursor requires a GitHub repo)."""
    return settings.marketing_ai_effective_provider == "cursor"


async def research_company_and_market(
    settings: Settings,
    company_context: str,
    extra_context: str | None = None,
) -> dict[str, Any]:
    extra = f"\nAdditional operator notes:\n{extra_context}\n" if extra_context else ""
    if use_cursor_cloud(settings):
        prompt = f"""You are a senior B2B marketing strategist. Given the company profile below, produce ONLY valid JSON (no markdown fences) with these keys:
- executive_summary: string
- positioning_angles: array of strings (3-6)
- audience_segments: array of strings
- category_trends: array of strings
- messaging_hooks: array of strings
- compliance_notes: string
- suggested_outreach_sequence: array of objects with keys step (int), channel (string), goal (string)

Company profile:
{company_context}
{extra}"""
        data = await run_cursor_agent_json(settings, prompt)
        if not isinstance(data, dict):
            raise ValueError("Unexpected research response shape")
        return data
    return await gemini.research_company_and_market(settings, company_context, extra_context)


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
    if use_cursor_cloud(settings):
        prompt = f"""You help build outreach prospect lists for sales/marketing teams.

IMPORTANT:
- Return fictional EXAMPLE prospects for workflow testing ONLY.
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

Return ONLY a JSON array (no markdown) of exactly {count} objects with keys:
email (example.com or example.org only), full_name, company_name, title, region, industry, notes, disclaimer"""
        data = await run_cursor_agent_json(settings, prompt)
        if not isinstance(data, list):
            raise ValueError("Unexpected leads response shape")
        return data
    return await gemini.suggest_leads(
        settings,
        company_context,
        research_json,
        region,
        industry,
        role_titles,
        company_size,
        count,
    )


async def draft_email_for_lead(
    settings: Settings,
    company_context: str,
    research_json: str,
    lead: dict[str, Any],
) -> dict[str, str]:
    if use_cursor_cloud(settings):
        prompt = f"""Write a concise professional cold outreach email as HTML (single main section, no external images).

Rules:
- Personalize using lead fields only; no fabricated achievements.
- Clear single CTA (e.g. book a 15-min call).
- Honest subject line.

Company:
{company_context}

Research (truncated):
{research_json[:8000]}

Lead JSON:
{json.dumps(lead, ensure_ascii=False)}

Return ONLY JSON (no markdown) with keys: subject, body_html, body_text (plain text, optional)."""
        data = await run_cursor_agent_json(settings, prompt)
        if not isinstance(data, dict):
            raise ValueError("Unexpected draft response shape")
        subject = str(data.get("subject", "Quick intro")).strip()
        body_html = str(data.get("body_html", "<p>Hello</p>")).strip()
        body_text = str(data.get("body_text", "")).strip() or None
        return {"subject": subject, "body_html": body_html, "body_text": body_text}
    return await gemini.draft_email_for_lead(settings, company_context, research_json, lead)


async def draft_emails_batch_cursor(
    settings: Settings,
    company_context: str,
    research_json: str,
    leads: list[Lead],
) -> dict[int, dict[str, str]]:
    """One Cursor agent run for all leads (avoids N sequential repo agents)."""
    rows = [
        {
            "lead_id": lead.id,
            "email": lead.email,
            "full_name": lead.full_name,
            "company_name": lead.company_name,
            "title": lead.title,
            "region": lead.region,
            "industry": lead.industry,
        }
        for lead in leads
    ]
    prompt = f"""You are writing personalized cold outreach for multiple leads at once.

For EACH lead, output one object in a JSON ARRAY only (no markdown), in the same order as input, with keys:
lead_id (int, must match input), subject, body_html, body_text (string or null)

Rules:
- HTML: single main section, no external images.
- Personalize from lead fields only; no fabricated achievements.
- Honest subject lines.

Company:
{company_context}

Research (truncated):
{research_json[:8000]}

Leads JSON:
{json.dumps(rows, ensure_ascii=False)}"""
    data = await run_cursor_agent_json(settings, prompt)
    if not isinstance(data, list):
        raise ValueError("Unexpected batch draft response shape (expected JSON array)")
    out: dict[int, dict[str, str]] = {}
    for item in data:
        if not isinstance(item, dict):
            continue
        lid = item.get("lead_id")
        if lid is None:
            continue
        try:
            iid = int(lid)
        except (TypeError, ValueError):
            continue
        subject = str(item.get("subject", "Quick intro")).strip()
        body_html = str(item.get("body_html", "<p>Hello</p>")).strip()
        body_text = str(item.get("body_text", "")).strip() or None
        out[iid] = {"subject": subject, "body_html": body_html, "body_text": body_text}
    return out
