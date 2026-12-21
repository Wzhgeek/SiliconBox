"""Conservative security response headers for every HTTP response.

Implemented as pure ASGI middleware (not ``BaseHTTPMiddleware``) and added as
the *outermost* middleware in ``app.main.create_app`` so the headers are also
present on responses short-circuited by authentication (401/503) and on CORS
preflight responses.  It only touches ``http.response.start``; streaming,
websockets and other scope types pass through unchanged.
"""

from __future__ import annotations

from collections.abc import Sequence

from starlette.types import ASGIApp, Message, Receive, Scope, Send

#: Restrict powerful device/browser capabilities the API/UI never needs.
#: Deliberately not restricting clipboard, fullscreen, or autoplay which normal
#: application UI may legitimately use.
PERMISSIONS_POLICY = (
    "accelerometer=(), camera=(), geolocation=(), gyroscope=(), "
    "magnetometer=(), microphone=(), payment=(), usb=()"
)

#: Header names are lowercase bytes as required by the ASGI spec.
SECURITY_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"permissions-policy", PERMISSIONS_POLICY.encode("latin-1")),
)


class SecurityHeadersMiddleware:
    """Inject conservative security headers into every HTTP response.

    Any pre-existing values for the same header names are replaced (not
    duplicated) so a single, authoritative value is emitted.
    """

    def __init__(
        self,
        app: ASGIApp,
        headers: Sequence[tuple[bytes, bytes]] | None = None,
    ) -> None:
        self.app = app
        self.headers = tuple(headers) if headers is not None else SECURITY_HEADERS
        self._header_names = frozenset(name.lower() for name, _ in self.headers)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                filtered = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() not in self._header_names
                ]
                filtered.extend(self.headers)
                message = {**message, "headers": filtered}
            await send(message)

        await self.app(scope, receive, send_with_security_headers)
