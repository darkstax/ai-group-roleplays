import pytest
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app


def test_debug_api_disabled_by_default():
    app = create_app(Settings())
    paths = {route.path for route in app.routes}
    assert "/api/debug/data/state" not in paths


def test_debug_api_enabled_when_explicitly_requested():
    app = create_app(Settings(enable_debug_api=True))
    paths = {route.path for route in app.routes}
    assert "/api/debug/data/state" in paths


def test_debug_api_forbidden_in_production():
    with pytest.raises(ValidationError, match="ENABLE_DEBUG_API cannot be enabled in production"):
        Settings(enable_debug_api=True, environment="production", secret_key="not-default", admin_master_key="configured")
