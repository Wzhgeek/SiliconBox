from fastapi import APIRouter

from app.db.neo4j import check_neo4j_health
from app.db.postgres import check_postgres_health
from app.schemas.health import HealthResponse, ServiceHealth

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    postgres_ok, postgres_message = check_postgres_health()
    neo4j_ok, neo4j_message = check_neo4j_health()
    status = "ok" if postgres_ok and neo4j_ok else "degraded"
    return HealthResponse(
        status=status,
        services={
            "postgres": ServiceHealth(ok=postgres_ok, message=postgres_message),
            "neo4j": ServiceHealth(ok=neo4j_ok, message=neo4j_message),
        },
    )

