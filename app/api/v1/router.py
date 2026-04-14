from fastapi import APIRouter

from app.api.v1.endpoints import auth, campaigns, companies, smtp

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(companies.router, prefix="/companies", tags=["companies"])
api_router.include_router(smtp.router, prefix="/smtp", tags=["smtp"])
api_router.include_router(campaigns.router, prefix="/campaigns", tags=["campaigns"])
