"""FastAPI exception handlers for custom AppException types."""

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.exceptions import AppException
from app.core.exceptions import ConfigurationError
from app.core.exceptions import NotFoundError
from app.core.exceptions import ServiceError
from app.core.exceptions import ValidationError


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.app_code, "message": exc.app_message},
    )


def register_exception_handlers(app):
    """Register all custom exception handlers on a FastAPI app."""
    for exc_cls in (AppException, NotFoundError, ValidationError, ConfigurationError, ServiceError):
        app.add_exception_handler(exc_cls, app_exception_handler)
