"""Security regression tests for the API-key boundary.

These tests use the minimal app for most cases (no DB/lifespan) and also
exercise the real middleware stack built by ``create_app`` with a probe route.
The shared test suite runs with ``APP_ENV=test`` from conftest; every
production-like case here builds its own Settings object or patches the auth
settings object explicitly.
"""

from __future__ import annotations

import hmac as hmac_module

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from app.core import auth as auth_module
from app.core import config as config_module
from app.core.auth import ApiKeyMiddleware
from app.core.config import Settings
from app.core.security_headers import PERMISSIONS_POLICY, SecurityHeadersMiddleware
from app.main import create_app

SECRET = "s3curity-test-key-9f4b2c1e7a"
ORIGIN = "http://localhost:3000"

PREFLIGHT_HEADERS = {
    "Origin": ORIGIN,
    "Access-Control-Request-Method": "GET",
    "Access-Control-Request-Headers": "x-api-key",
}


def make_settings(**overrides) -> Settings:
    """Fresh Settings object that ignores the repo-root .env file.

    Explicit init values beat process env vars (which conftest sets to
    APP_ENV=test), so these objects behave like production-like settings.
    """
    values = {"app_env": "local", "app_api_key": SECRET}
    values.update(overrides)
    return Settings(_env_file=None, **values)


def make_app(
    settings_obj: Settings,
    *,
    with_cors: bool = True,
    with_security_headers: bool = True,
) -> FastAPI:
    """Minimal FastAPI app with the same middleware order used by create_app."""
    app = FastAPI()

    @app.get("/api/v1/health")
    @app.get("/api/v1/health/")
    async def health():
        return {"status": "ok"}

    @app.get("/api/v1/projects")
    async def projects():
        return {"data": []}

    @app.options("/api/v1/projects")
    async def projects_options():
        return {"ok": True}

    # Starlette: last added runs outermost. Auth inner, CORS outside it,
    # security headers outermost (same relative order as create_app).
    app.add_middleware(ApiKeyMiddleware, settings_getter=lambda: settings_obj)
    if with_cors:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[ORIGIN],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    if with_security_headers:
        app.add_middleware(SecurityHeadersMiddleware)
    return app


def assert_security_headers(response) -> None:
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("referrer-policy") == "no-referrer"
    assert response.headers.get("permissions-policy") == PERMISSIONS_POLICY
    # Exactly one value for each header (no duplicates from middleware layers).
    for name in (
        "x-content-type-options",
        "x-frame-options",
        "referrer-policy",
        "permissions-policy",
    ):
        assert len(response.headers.get_list(name)) == 1, name


def test_conftest_sets_test_env_before_settings_import() -> None:
    # conftest.py must win over root .env (which sets APP_ENV=local).
    assert config_module.settings.app_env == "test"
    assert auth_module.settings is config_module.settings


# ---------------------------------------------------------------------------
# Health endpoint is anonymous; only the exact path is.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "app_env,api_key",
    [("local", None), ("local", SECRET), ("production", SECRET)],
)
@pytest.mark.parametrize("path", ["/api/v1/health", "/api/v1/health/"])
def test_health_is_anonymous(app_env, api_key, path) -> None:
    client = TestClient(make_app(make_settings(app_env=app_env, app_api_key=api_key)))
    response = client.get(path)
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert_security_headers(response)


@pytest.mark.parametrize(
    "path",
    [
        "/health",
        "/foo/health",
        "/api/v1/healthz",
        "/api/v1/health/extra",
        "/api/v1/health//",
        "/api/v1/foo/health",
        "/api/v1/projects/health",
        "/api/v1/projects/health/",
    ],
)
def test_health_suffix_paths_do_not_bypass_auth(path: str) -> None:
    # Unconfigured local: suffix path must still fail closed with 503.
    unconfigured = TestClient(make_app(make_settings(app_env="local", app_api_key=None)))
    assert unconfigured.get(path).status_code == 503, path

    # Configured: without credentials it must be 401 (not routed as health).
    configured = TestClient(make_app(make_settings()))
    assert configured.get(path).status_code == 401, path

    # With a valid credential the request reaches routing (no auth bypass here).
    routed = configured.get(path, headers={"X-API-Key": SECRET}, follow_redirects=False)
    assert routed.status_code in {307, 404}, path


# ---------------------------------------------------------------------------
# Fail closed when APP_API_KEY is not configured (non-test envs only).
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "app_env",
    ["local", "development", "staging", "production", "prod", "", "testing", "tests"],
)
@pytest.mark.parametrize("api_key", [None, "", "   "])
def test_non_test_env_without_configured_key_fails_closed(app_env, api_key) -> None:
    client = TestClient(make_app(make_settings(app_env=app_env, app_api_key=api_key)))
    response = client.get(
        "/api/v1/projects",
        headers={"X-API-Key": "any-value", "Authorization": "Bearer any-value"},
    )
    assert response.status_code == 503
    body = response.json()
    assert set(body) == {"code", "message"}
    assert body["code"] == "AUTH_NOT_CONFIGURED"
    assert isinstance(body["message"], str) and body["message"]
    assert "www-authenticate" not in response.headers
    assert_security_headers(response)


@pytest.mark.parametrize("app_env", ["test", "TEST", " test "])
@pytest.mark.parametrize("api_key", [None, SECRET])
def test_test_env_bypasses_authentication(app_env, api_key) -> None:
    client = TestClient(make_app(make_settings(app_env=app_env, app_api_key=api_key)))
    assert client.get("/api/v1/projects").status_code == 200
    assert client.get("/api/v1/projects", headers={"X-API-Key": "wrong"}).status_code == 200


# ---------------------------------------------------------------------------
# Configured key: accepted headers only, 401 otherwise.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "label,headers",
    [
        ("no credentials", {}),
        ("wrong x-api-key", {"X-API-Key": "definitely-wrong"}),
        ("key missing last char", {"X-API-Key": SECRET[:-1]}),
        ("key with extra suffix", {"X-API-Key": SECRET + "x"}),
        ("wrong bearer", {"Authorization": "Bearer definitely-wrong"}),
        ("empty x-api-key", {"X-API-Key": ""}),
        ("empty bearer", {"Authorization": "Bearer "}),
        ("basic scheme", {"Authorization": "Basic " + SECRET}),
        ("raw secret without scheme", {"Authorization": SECRET}),
        ("secret in unrelated header", {"X-Api-Token": SECRET}),
        ("bearer with extra token", {"Authorization": "Bearer " + SECRET + " extra"}),
    ],
)
def test_configured_missing_or_wrong_credentials_return_401(label, headers) -> None:
    client = TestClient(make_app(make_settings()))
    response = client.get("/api/v1/projects", headers=headers)
    assert response.status_code == 401, label
    body = response.json()
    assert set(body) == {"code", "message"}
    assert body["code"] == "UNAUTHORIZED"
    assert isinstance(body["message"], str) and body["message"]
    assert response.headers.get("www-authenticate") == "Bearer"
    assert SECRET not in response.text
    assert_security_headers(response)


def test_query_param_api_key_is_not_accepted() -> None:
    client = TestClient(make_app(make_settings()))

    query_only = client.get("/api/v1/projects", params={"api_key": SECRET})
    assert query_only.status_code == 401
    assert query_only.json()["code"] == "UNAUTHORIZED"

    query_plus_wrong_header = client.get(
        "/api/v1/projects",
        params={"api_key": SECRET},
        headers={"X-API-Key": "wrong"},
    )
    assert query_plus_wrong_header.status_code == 401

    # A correct header still works and the irrelevant query parameter is ignored.
    header_with_query = client.get(
        "/api/v1/projects",
        params={"api_key": "wrong"},
        headers={"X-API-Key": SECRET},
    )
    assert header_with_query.status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"X-API-Key": SECRET},
        {"Authorization": f"Bearer {SECRET}"},
        {"Authorization": f"bearer {SECRET}"},
        {"x-api-key": SECRET},
    ],
)
def test_valid_header_credentials_succeed(headers) -> None:
    client = TestClient(make_app(make_settings()))
    response = client.get("/api/v1/projects", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"data": []}
    assert_security_headers(response)


def test_valid_credential_in_either_header_is_accepted() -> None:
    client = TestClient(make_app(make_settings()))
    response = client.get(
        "/api/v1/projects",
        headers={"X-API-Key": "wrong", "Authorization": f"Bearer {SECRET}"},
    )
    assert response.status_code == 200
    response = client.get(
        "/api/v1/projects",
        headers={"X-API-Key": SECRET, "Authorization": "Bearer wrong"},
    )
    assert response.status_code == 200


def test_credentials_use_hmac_compare_digest_on_utf8_bytes(monkeypatch) -> None:
    calls = []
    real_compare_digest = hmac_module.compare_digest

    def spy(left, right, *args, **kwargs):
        calls.append((left, right))
        return real_compare_digest(left, right, *args, **kwargs)

    monkeypatch.setattr(auth_module.hmac, "compare_digest", spy)
    client = TestClient(make_app(make_settings()))

    wrong = client.get("/api/v1/projects", headers={"X-API-Key": "wrong"})
    assert wrong.status_code == 401
    assert isinstance(calls[0][0], bytes) and isinstance(calls[0][1], bytes)
    assert (b"wrong", SECRET.encode("utf-8")) in calls

    calls.clear()
    right = client.get("/api/v1/projects", headers={"Authorization": f"Bearer {SECRET}"})
    assert right.status_code == 200
    assert (SECRET.encode("utf-8"), SECRET.encode("utf-8")) in calls


def test_credentials_match_handles_non_ascii_keys_as_utf8() -> None:
    key = "密钥-ключ-🔑"
    assert auth_module.credentials_match([key], key) is True
    assert auth_module.credentials_match([key + "x"], key) is False
    assert auth_module.credentials_match(["wrong"], key) is False
    # Unencodable input must be a mismatch, never a 500.
    assert auth_module.credentials_match(["\ud800"], key) is False


# ---------------------------------------------------------------------------
# CORS preflight stays anonymous and keeps its headers.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "settings_kwargs",
    [
        {"app_env": "local", "app_api_key": SECRET},
        {"app_env": "local", "app_api_key": None},
        {"app_env": "production", "app_api_key": SECRET},
    ],
)
def test_cors_preflight_is_anonymous(settings_kwargs) -> None:
    client = TestClient(make_app(make_settings(**settings_kwargs)))
    response = client.options("/api/v1/projects", headers=PREFLIGHT_HEADERS)
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == ORIGIN
    assert "GET" in response.headers.get("access-control-allow-methods", "")
    assert response.headers.get("access-control-allow-headers", "").lower() == "x-api-key"
    assert_security_headers(response)


def test_api_key_middleware_exempts_preflight_without_cors_middleware() -> None:
    client = TestClient(
        make_app(make_settings(app_env="local", app_api_key=None), with_cors=False)
    )
    preflight = client.options("/api/v1/projects", headers=PREFLIGHT_HEADERS)
    assert preflight.status_code == 200
    assert preflight.json() == {"ok": True}

    # Bare OPTIONS without preflight headers is not exempt.
    bare = client.options("/api/v1/projects")
    assert bare.status_code == 503


def test_plain_options_without_preflight_headers_requires_auth() -> None:
    unconfigured = TestClient(make_app(make_settings(app_env="local", app_api_key=None)))
    assert unconfigured.options("/api/v1/projects").status_code == 503

    configured = TestClient(make_app(make_settings()))
    assert configured.options("/api/v1/projects").status_code == 401
    # Origin alone (no Access-Control-Request-Method) is not a preflight.
    assert configured.options("/api/v1/projects", headers={"Origin": ORIGIN}).status_code == 401


@pytest.mark.parametrize(
    "api_key,expected_status",
    [(None, 503), (SECRET, 401)],
)
def test_auth_rejections_still_carry_cors_headers(api_key, expected_status) -> None:
    client = TestClient(make_app(make_settings(app_env="local", app_api_key=api_key)))
    response = client.get("/api/v1/projects", headers={"Origin": ORIGIN})
    assert response.status_code == expected_status
    assert response.headers.get("access-control-allow-origin") == ORIGIN
    assert_security_headers(response)


# ---------------------------------------------------------------------------
# Security headers on 200 / 401 / 503.
# ---------------------------------------------------------------------------


def test_security_headers_on_success_401_and_503() -> None:
    client = TestClient(make_app(make_settings()))
    unauthorized = client.get("/api/v1/projects")
    assert unauthorized.status_code == 401
    assert_security_headers(unauthorized)

    success = client.get("/api/v1/projects", headers={"X-API-Key": SECRET})
    assert success.status_code == 200
    assert_security_headers(success)

    unconfigured = TestClient(make_app(make_settings(app_env="local", app_api_key=None)))
    unavailable = unconfigured.get("/api/v1/projects")
    assert unavailable.status_code == 503
    assert_security_headers(unavailable)


# ---------------------------------------------------------------------------
# Full create_app stack checks (no DB/lifespan touched).
# ---------------------------------------------------------------------------


def test_create_app_health_route_is_anonymous(monkeypatch) -> None:
    monkeypatch.setattr(auth_module, "settings", make_settings(app_env="local", app_api_key=None))
    monkeypatch.setattr("app.api.routes.health.check_postgres_health", lambda: (True, "connected"))
    monkeypatch.setattr("app.api.routes.health.check_neo4j_health", lambda: (True, "connected"))

    app = create_app()
    client = TestClient(app)

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert_security_headers(health)
    assert health.headers.get("x-request-id")

    # Optional single trailing slash is still anonymous (redirect then 200).
    health_slash = client.get("/api/v1/health/")
    assert health_slash.status_code == 200

    # Suffix path is NOT the health endpoint: unconfigured local -> 503.
    suffix = client.get("/api/v1/health/extra")
    assert suffix.status_code == 503
    assert suffix.json()["code"] == "AUTH_NOT_CONFIGURED"


def test_create_app_middleware_stack_headers_ids_auth_and_preflight(monkeypatch) -> None:
    # Make the CORS allowed origin deterministic regardless of the root .env.
    monkeypatch.setattr(config_module.settings, "cors_allow_origins", [ORIGIN])
    configured = make_settings(app_env="local", app_api_key=SECRET)
    monkeypatch.setattr(auth_module, "settings", configured)

    app = create_app()

    @app.get("/api/v1/__security_probe")
    async def security_probe():
        return {"ok": True}

    client = TestClient(app)

    # 401 through the real stack: WWW-Authenticate, CORS, security headers, ID.
    r401 = client.get("/api/v1/__security_probe", headers={"Origin": ORIGIN})
    assert r401.status_code == 401
    assert r401.headers.get("www-authenticate") == "Bearer"
    assert r401.headers.get("access-control-allow-origin") == ORIGIN
    assert_security_headers(r401)
    request_id_401 = r401.headers.get("x-request-id")
    assert request_id_401

    # 200 with X-API-Key and with Bearer.
    r200 = client.get("/api/v1/__security_probe", headers={"X-API-Key": SECRET})
    assert r200.status_code == 200
    assert r200.json() == {"ok": True}
    assert r200.headers.get("x-request-id")
    assert r200.headers.get("x-request-id") != request_id_401
    assert_security_headers(r200)

    rbearer = client.get(
        "/api/v1/__security_probe", headers={"Authorization": f"Bearer {SECRET}"}
    )
    assert rbearer.status_code == 200

    # Preflight remains anonymous and still gets security headers + request ID.
    preflight = client.options("/api/v1/__security_probe", headers=PREFLIGHT_HEADERS)
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == ORIGIN
    assert preflight.headers.get("x-request-id")
    assert_security_headers(preflight)

    # 503 with the same app when auth settings have no key in local env.
    monkeypatch.setattr(auth_module, "settings", make_settings(app_env="local", app_api_key=None))
    r503 = client.get("/api/v1/__security_probe")
    assert r503.status_code == 503
    assert r503.json()["code"] == "AUTH_NOT_CONFIGURED"
    assert r503.headers.get("x-request-id")
    assert r503.headers.get("x-request-id") != request_id_401
    assert_security_headers(r503)

    # Query-only key still rejected through the real stack.
    monkeypatch.setattr(auth_module, "settings", configured)
    rquery = client.get("/api/v1/__security_probe", params={"api_key": SECRET})
    assert rquery.status_code == 401

    # Default conftest settings (APP_ENV=test) bypass works on the probe too.
    monkeypatch.setattr(auth_module, "settings", config_module.settings)
    assert auth_module.settings.app_env == "test"
    assert client.get("/api/v1/__security_probe").status_code == 200
