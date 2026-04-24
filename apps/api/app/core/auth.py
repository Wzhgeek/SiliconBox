"""API Key authentication middleware.

Reads key from X-API-Key header, Authorization: Bearer <key>, or api_key query param.
If APP_API_KEY is not configured (development mode), all requests are allowed.
/health endpoint is always exempt.
"""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import settings


class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Exempt health endpoint
        if request.url.path.rstrip("/").endswith("/health"):
            return await call_next(request)

        # No API key configured → development mode, allow all
        api_key = settings.app_api_key
        if not api_key:
            return await call_next(request)

        # Extract key from multiple sources
        provided = (
            request.headers.get("X-API-Key")
            or self._extract_bearer(request)
            or request.query_params.get("api_key")
        )

        if provided != api_key:
            return JSONResponse(
                status_code=401,
                content={"code": "UNAUTHORIZED", "message": "Invalid or missing API key"},
            )

        return await call_next(request)

    @staticmethod
    def _extract_bearer(request: Request) -> str | None:
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        return None
