from pydantic import BaseModel


class ServiceHealth(BaseModel):
    ok: bool
    message: str


class HealthResponse(BaseModel):
    status: str
    services: dict[str, ServiceHealth]

