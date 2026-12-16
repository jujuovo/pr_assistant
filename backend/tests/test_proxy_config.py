"""The public origin follows the host proxy, never the internal port."""
import runpy
from pathlib import Path

import pytest


@pytest.mark.parametrize("setting, secure", [(None, True), ("true", True), ("false", False), ("typo", True)])
def test_production_proxy_origin(monkeypatch, setting, secure):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "test-only")
    monkeypatch.setenv("PUBLIC_HOST", "192.0.2.10")
    if setting is None:
        monkeypatch.delenv("SESSION_COOKIE_SECURE", raising=False)
    else:
        monkeypatch.setenv("SESSION_COOKIE_SECURE", setting)
    config = runpy.run_path(str(Path(__file__).parents[1] / "config.py"))["Config"]
    assert config.SESSION_COOKIE_SECURE is secure
    assert config.TRUSTED_ORIGINS == {"https://192.0.2.10" if secure else "http://192.0.2.10"}
