"""Run a Cursor Cloud Agent task and parse JSON from the assistant transcript.

Uses https://api.cursor.com/v0/agents (see Cursor Cloud Agents API).
Requires a GitHub repository the key can access (`CURSOR_CLOUD_AGENT_REPOSITORY`).

Git ref handling: `CURSOR_CLOUD_AGENT_GIT_REF=auto` (recommended) resolves the repo's
default branch name via GitHub's API (e.g. main). Cursor's API expects a **branch name** here,
not a commit SHA — SHAs are rejected with a misleading "branch" error.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import Settings
from app.services.json_utils import parse_json_block


def _auth(settings: Settings) -> tuple[str, str]:
    if not settings.cursor_api_key:
        raise ValueError("CURSOR_API_KEY is not configured")
    return (settings.cursor_api_key, "")


def normalize_github_repo_url(url: str) -> str:
    u = (url or "").strip().rstrip("/")
    if u.lower().endswith(".git"):
        u = u[:-4].rstrip("/")
    return u


def parse_github_owner_repo(repository_https: str) -> tuple[str, str] | None:
    u = normalize_github_repo_url(repository_https)
    parsed = urlparse(u)
    host = (parsed.netloc or "").lower().removeprefix("www.")
    if host != "github.com":
        return None
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) >= 2:
        return parts[0], parts[1]
    return None


def _github_headers(settings: Settings) -> dict[str, str]:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = (settings.github_api_token or "").strip()
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def fetch_github_default_branch(settings: Settings, repository_https: str) -> str | None:
    pr = parse_github_owner_repo(repository_https)
    if not pr:
        return None
    owner, repo = pr
    try:
        r = httpx.get(
            f"https://api.github.com/repos/{owner}/{repo}",
            timeout=20.0,
            headers=_github_headers(settings),
        )
        if r.status_code == 200:
            b = (r.json().get("default_branch") or "").strip()
            return b or None
    except Exception:  # noqa: BLE001
        return None
    return None




def build_cursor_prompt(prompt_text: str, settings: Settings) -> str:
    workdir = (settings.cursor_cloud_agent_workdir or "").strip().strip("/")
    if not workdir:
        return prompt_text
    return (
        f"Repository working directory requirement: all code changes and file references must be under '{workdir}/'. "
        "Do not modify files outside this directory unless explicitly asked.\n\n"
        + prompt_text
    )

def resolve_cursor_source_ref(settings: Settings) -> str:
    """Branch name for Cursor `source.ref` (must exist on GitHub; Cursor does not accept SHAs here)."""
    repo = normalize_github_repo_url(settings.cursor_cloud_agent_repository)
    raw = (settings.cursor_cloud_agent_git_ref or "").strip()
    key = raw.lower()

    if key in ("", "auto", "default", "head"):
        return fetch_github_default_branch(settings, repo) or "main"
    return raw


async def run_cursor_agent_json(settings: Settings, prompt_text: str) -> Any:
    """Launch one cloud agent, wait until finished, return parsed JSON from assistant messages."""
    if not settings.cursor_cloud_agent_repository:
        raise ValueError(
            "CURSOR_CLOUD_AGENT_REPOSITORY is required when AI_PROVIDER=cursor "
            "(HTTPS GitHub URL the Cursor API key can access)."
        )
    base = settings.cursor_api_base.rstrip("/")
    auth = _auth(settings)
    wait = max(30, settings.cursor_agent_max_wait_seconds)
    poll = max(3, settings.cursor_agent_poll_seconds)

    repo_url = normalize_github_repo_url(settings.cursor_cloud_agent_repository)
    git_ref = resolve_cursor_source_ref(settings)

    body: dict[str, Any] = {
        "prompt": {"text": build_cursor_prompt(prompt_text, settings)},
        "source": {
            "repository": repo_url,
            "ref": git_ref,
        },
        "target": {"autoCreatePr": False},
    }
    model = (settings.cursor_model or "default").strip()
    if model:
        body["model"] = model

    timeout = httpx.Timeout(wait + 120.0, connect=30.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.post(f"{base}/v0/agents", json=body, auth=auth)
        if r.status_code >= 400:
            raise RuntimeError(f"Cursor API error {r.status_code}: {r.text[:2000]}")
        agent_id = r.json().get("id")
        if not agent_id:
            raise RuntimeError(f"Cursor API returned no agent id: {r.text[:2000]}")

        terminal: str | None = None
        last_payload: dict = {}
        elapsed = 0
        while elapsed < wait:
            await asyncio.sleep(poll)
            elapsed += poll
            s = await client.get(f"{base}/v0/agents/{agent_id}", auth=auth)
            if s.status_code >= 400:
                raise RuntimeError(f"Cursor API error {s.status_code}: {s.text[:2000]}")
            try:
                last_payload = s.json()
            except Exception:  # noqa: BLE001
                last_payload = {}
            status = str(last_payload.get("status") or "").upper()
            if status in ("FINISHED", "FAILED", "ERROR", "CANCELLED"):
                terminal = status
                break

        try:
            if terminal is None:
                try:
                    await client.post(f"{base}/v0/agents/{agent_id}/stop", auth=auth)
                except Exception:  # noqa: BLE001
                    pass
                raise TimeoutError(f"Cursor agent {agent_id} did not finish within {wait}s")

            if terminal != "FINISHED":
                detail = json.dumps(last_payload, indent=2)[:4000] if last_payload else ""
                raise RuntimeError(f"Cursor agent ended with status={terminal}. Body:\n{detail}")

            conv = await client.get(f"{base}/v0/agents/{agent_id}/conversation", auth=auth)
            if conv.status_code >= 400:
                raise RuntimeError(f"Cursor conversation error {conv.status_code}: {conv.text[:2000]}")
            messages = conv.json().get("messages") or []
            texts = [m.get("text", "") for m in messages if m.get("type") == "assistant_message"]
            combined = "\n".join(t for t in texts if t)
            if not combined.strip():
                raise RuntimeError("Cursor agent returned no assistant text to parse as JSON.")
            return parse_json_block(combined)
        finally:
            if settings.cursor_agent_delete_after:
                try:
                    await client.delete(f"{base}/v0/agents/{agent_id}", auth=auth)
                except Exception:  # noqa: BLE001
                    pass
