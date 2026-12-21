"""Fail-closed API-key authentication middleware.

Access policy, evaluated in this order for every HTTP request:

1. CORS preflight (``OPTIONS`` with ``Origin`` and
   ``Access-Control-Request-Method`` headers) passes anonymously so the CORS
   middleware can answer it.
2. The exact health endpoint (``GET``/``HEAD`` ``/api/v1/health``, with one
   optional trailing slash) passes anonymously.  This is an exact path match;
   suffix matching (e.g. ``/foo/health``) is deliberately *not* used.
3. ``APP_ENV=test`` bypasses authentication.  This exists **only** for the
   automated test suite and must never be used in a deployed environment.
4. If ``APP_API_KEY`` is missing, empty, or whitespace-only, every remaining
   request fails closed with ``503 AUTH_NOT_CONFIGURED`` (never "allow all").
5. Otherwise the request must present the configured key in ``X-API-Key`` or
   ``Authorization: Bearer <key>``.  The query parameter ``api_key`` is never
   read (URLs leak into access logs and browser history).  Keys are compared
   with ``hmac.compare_digest`` over UTF-8 bytes.  Missing/invalid credentials
   return ``401 UNAUTHORIZED`` with ``WWW-Authenticate: Bearer``.

The configured key is read from settings at request time (not captured at
import time), so tests and operators can patch/replace settings and have the
next request observe the change.
"""

from __future__ import annotations

import hmac
from collections.abc import Callable
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from app.core.config import settings

#: Exact paths that are anonymous for GET/HEAD.  Keep this an allow-list.
HEALTH_PATHS = frozenset({"/api/v1/health", "/api/v1/health/"})

AUTH_NOT_CONFIGURED_CODE = "AUTH_NOT_CONFIGURED"
UNAUTHORIZED_CODE = "UNAUTHORIZED"

UNAUTHORIZED_MESSAGE = "Invalid or missing API key"
AUTH_NOT_CONFIGURED_MESSAGE = "API key authentication is not configured for this environment"

UNAUTHORIZED_HEADERS = {"WWW-Authenticate": "Bearer"}


def is_public_path(request: Request) -> bool:
    """Return True only for the anonymous health endpoint or a CORS preflight.

    ``request.url.path`` is matched against an exact allow-list.  Never use
    ``endswith("health")`` here: paths such as ``/api/v1/projects/health`` must
    still require authentication.
    """
    if request.method in {"GET", "HEAD"} and request.url.path in HEALTH_PATHS:
        return True

    # Mirror Starlette's CORSMiddleware preflight detection.  A bare OPTIONS
    # request without these headers is *not* a preflight and stays protected.
    if (
        request.method == "OPTIONS"
        and "origin" in request.headers
        and "access-control-request-method" in request.headers
    ):
        return True

    return False


def test_bypass_enabled(current_settings: Any) -> bool:
    """``APP_ENV=test`` is the explicit, documented TEST-ONLY auth bypass."""
    app_env = getattr(current_settings, "app_env", None) or ""
    return str(app_env).strip().lower() == "test"


def configured_api_key(current_settings: Any) -> str | None:
    """Return the configured key, or None when auth is not configured.

    A missing, non-string, empty, or whitespace-only value means "not
    configured" and must fail closed with 503 for non-test environments.
    """
    value = getattr(current_settings, "app_api_key", None)
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def extract_bearer_token(authorization: str | None) -> str | None:
    """Extract the token from an ``Authorization: Bearer <token>`` header."""
    if not authorization:
        return None
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer":
        return None
    token = token.strip()
    return token or None


def extract_api_key_candidates(request: Request) -> list[str]:
    """Return credentials offered via the two accepted header mechanisms.

    The ``api_key`` query parameter is intentionally not read.  If both
    headers are present, each is checked independently; a valid credential in
    either location is sufficient.
    """
    candidates: list[str] = []

    header_key = request.headers.get("x-api-key")
    if header_key:
        candidates.append(header_key)

    bearer_token = extract_bearer_token(request.headers.get("authorization"))
    if bearer_token:
        candidates.append(bearer_token)

    return candidates


def credentials_match(candidates: list[str], expected_key: str) -> bool:
    """Compare all offered credentials with the configured key in constant time.

    Both operands are encoded as UTF-8 bytes (``hmac.compare_digest`` raises
    ``TypeError`` for non-ASCII ``str`` on some Python versions).  Every
    candidate is compared (no early exit) so the work does not depend on which
    header matched.
    """
    expected = expected_key.encode("utf-8")
    matched = False
    for candidate in candidates:
        try:
            provided = candidate.encode("utf-8")
        except UnicodeEncodeError:
            # e.g. lone surrogates; cannot be a valid key, never a 500.
            continue
        if hmac.compare_digest(provided, expected):
            matched = True
    return matched


def _error_response(
    status_code: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
) -> Response:
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message": message},
        headers=headers,
    )


class ApiKeyMiddleware(BaseHTTPMiddleware):
    """Enforce the API access policy described in the module docstring.

    ``settings_getter`` is an optional injection point for tests (or future
    per-app configuration).  When omitted, the module-level ``settings``
    object is resolved at request time so attribute/monkeypatch changes are
    observed without rebuilding the middleware stack.
    """

    def __init__(self, app: ASGIApp, settings_getter: Callable[[], Any] | None = None) -> None:
        super().__init__(app)
        self._settings_getter = settings_getter

    def _get_settings(self) -> Any:
        if self._settings_getter is not None:
            return self._settings_getter()
        return settings

    async def dispatch(self, request: Request, call_next):
        # 1) CORS preflight and the exact health endpoint are anonymous.
        if is_public_path(request):
            return await call_next(request)

        current_settings = self._get_settings()

        # 2) TEST-ONLY bypass.  Every other environment is authenticated or
        # fails closed below.
        if test_bypass_enabled(current_settings):
            return await call_next(request)

        # 3) Missing configuration must fail closed, never allow.
        api_key = configured_api_key(current_settings)
        if api_key is None:
            return _error_response(
                503,
                AUTH_NOT_CONFIGURED_CODE,
                AUTH_NOT_CONFIGURED_MESSAGE,
            )

        # 4) Constant-time credential check.  Query-string keys are not read.
        candidates = extract_api_key_candidates(request)
        if not candidates or not credentials_match(candidates, api_key):
            return _error_response(
                401,
                UNAUTHORIZED_CODE,
                UNAUTHORIZED_MESSAGE,
                headers=UNAUTHORIZED_HEADERS,
            )

        return await call_next(request)
