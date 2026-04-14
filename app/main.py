import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.services.cursor_agent_llm import resolve_cursor_source_ref

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    if s.is_test_mode:
        logger.warning("APP_MODE=test — all outbound mail goes to %s", s.test_mail_sink)
    eff = s.marketing_ai_effective_provider
    logger.warning("Marketing AI effective provider: %s (AI_PROVIDER=%s)", eff, s.ai_provider)
    if s.ai_provider == "cursor" and eff == "gemini":
        logger.warning(
            "AI_PROVIDER=cursor but no GitHub repo configured — using Gemini. "
            "Set CURSOR_CLOUD_AGENT_REPOSITORY when you want Cursor Cloud Agents."
        )
    if eff == "cursor":
        try:
            resolved_ref = resolve_cursor_source_ref(s)
        except Exception as exc:  # noqa: BLE001
            resolved_ref = f"(resolve failed: {exc})"
        logger.warning(
            "Cursor Cloud Agents: repo=%s source.ref=%s (CURSOR_CLOUD_AGENT_GIT_REF=%s) model=%s",
            s.cursor_cloud_agent_repository,
            resolved_ref,
            s.cursor_cloud_agent_git_ref,
            s.cursor_model,
        )
    yield


settings = get_settings()

app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health")
def health() -> dict[str, str]:
    s = get_settings()
    return {"status": "ok", "marketing_ai": s.marketing_ai_effective_provider}
