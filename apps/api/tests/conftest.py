"""Pytest bootstrap: force the TEST-ONLY auth bypass before app settings load.

``APP_ENV=test`` is the explicit, documented test-only bypass of the API-key
boundary.  It must be in ``os.environ`` *before* ``app.core.config`` is
imported: Settings reads the repository-root ``.env`` (which may set
``APP_ENV=local`` and/or a real ``APP_API_KEY``), and process environment
variables take precedence over values from the ``.env`` file.

Existing API tests construct ``create_app()`` and call it without credentials;
this keeps them working.  Security tests that need production-like behaviour
build their own ``Settings(...)`` object (or monkeypatch the auth settings)
instead of relying on this environment default.
"""

from __future__ import annotations

import os

# Must run before any `app.*` import in collected test modules.
os.environ["APP_ENV"] = "test"
# Do not inherit a developer/CI API key into the test process; tests that need
# a configured key explicitly construct Settings with one.
os.environ.pop("APP_API_KEY", None)
