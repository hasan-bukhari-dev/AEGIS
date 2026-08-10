from fastapi import APIRouter

from aegis_api.api.routes.health import router as health_router
from aegis_api.api.routes.monitoring import router as monitoring_router
from aegis_api.api.routes.versioning import router as versioning_router
from aegis_api.api.routes.presentation import router as presentation_router
from aegis_api.api.routes.governance import router as governance_router
from aegis_api.api.routes.analytics import router as analytics_router
from aegis_api.api.routes.experience import router as experience_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(monitoring_router)
api_router.include_router(versioning_router)
api_router.include_router(presentation_router)
api_router.include_router(governance_router)
api_router.include_router(analytics_router)

api_router.include_router(experience_router)
