from functools import lru_cache
from pathlib import Path
from typing import List, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env — stable path even if cwd is not backend/
_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ENV_FILE), env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Marketing Hub"
    debug: bool = False
    secret_key: str
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173"

    database_url: str

    # test: all outbound mail delivers to test_mail_sink; live: real recipients
    app_mode: Literal["test", "live"] = "live"
    test_mail_sink: str = "no-reply@deweagle.com"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # Marketing AI: gemini (Google AI Studio) or cursor (Cursor Cloud Agents API)
    ai_provider: Literal["gemini", "cursor"] = "gemini"
    cursor_api_key: str = ""
    cursor_api_base: str = "https://api.cursor.com"
    cursor_cloud_agent_repository: str = ""
    # Optional repo subdirectory focus for prompts, e.g. "backend"
    cursor_cloud_agent_workdir: str = ""
    # auto = ask GitHub for default_branch name (e.g. main) — Cursor source.ref must be a branch name
    cursor_cloud_agent_git_ref: str = "auto"
    cursor_model: str = "default"
    cursor_agent_max_wait_seconds: int = 600
    cursor_agent_poll_seconds: int = 8
    cursor_agent_delete_after: bool = True
    # Optional — needed for private repos so we can resolve default branch / commit SHA via GitHub API
    github_api_token: str = ""

    platform_smtp_host: str = ""
    platform_smtp_port: int = 587
    platform_smtp_user: str = ""
    platform_smtp_password: str = ""
    platform_smtp_from_email: str = ""
    platform_smtp_from_name: str = "Marketing Hub"
    platform_smtp_use_tls: bool = True

    @field_validator("app_mode", mode="before")
    @classmethod
    def normalize_app_mode(cls, v: object) -> str:
        if v is None or (isinstance(v, str) and not v.strip()):
            return "live"
        s = str(v).strip().lower()
        if s not in ("test", "live"):
            raise ValueError("APP_MODE must be 'test' or 'live'")
        return s

    @property
    def is_test_mode(self) -> bool:
        return self.app_mode == "test"

    @property
    def marketing_ai_effective_provider(self) -> Literal["gemini", "cursor"]:
        """Cursor Cloud Agents require a GitHub repo; without it we use Gemini."""
        if self.ai_provider != "cursor":
            return "gemini"
        key = (self.cursor_api_key or "").strip()
        repo = (self.cursor_cloud_agent_repository or "").strip()
        if key and repo:
            return "cursor"
        return "gemini"

    @field_validator("ai_provider", mode="before")
    @classmethod
    def normalize_ai_provider(cls, v: object) -> str:
        if v is None or (isinstance(v, str) and not v.strip()):
            return "gemini"
        s = str(v).strip().lower()
        if s not in ("gemini", "cursor"):
            raise ValueError("AI_PROVIDER must be 'gemini' or 'cursor'")
        return s

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
