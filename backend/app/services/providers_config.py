"""Shared lazy loader for the default AI provider config (config/providers.json).

Providers are cached by the current `settings.providers_config` path, so tests
that point the setting at a temporary file naturally get fresh data.
"""

import json

from app.config import settings

_cache_path: str | None = None
_cache_data: dict | None = None


def load_providers() -> dict:
    """Return the provider config JSON, cached per providers_config path."""
    global _cache_path, _cache_data
    current = settings.providers_config
    if _cache_data is None or _cache_path != current:
        with open(current, "r", encoding="utf-8") as f:
            _cache_data = json.load(f)
        _cache_path = current
    return _cache_data


def invalidate_providers_cache() -> None:
    """Drop the cached provider config (mainly for tests)."""
    global _cache_path, _cache_data
    _cache_path = None
    _cache_data = None
