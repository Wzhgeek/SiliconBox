from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.llm import router as llm_router
from app.api.routes.projects import router as projects_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(llm_router, tags=["llm"])
api_router.include_router(projects_router, tags=["projects"])
api_router.include_router(jobs_router, tags=["jobs"])
