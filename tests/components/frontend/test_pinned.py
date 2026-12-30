"""Test that the dashboard shipped inside the integration is preferred."""

from pathlib import Path

import pytest

from homeassistant.components import frontend


def test_pinned_frontend(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The pinned dashboard replaces the installed package, a development repo wins."""
    monkeypatch.setattr(frontend, "PINNED_FRONTEND", tmp_path)
    monkeypatch.setattr(frontend, "HAS_PINNED_FRONTEND", True)
    assert frontend._frontend_root(None) == tmp_path
    assert frontend._frontend_root("/repo") == Path("/repo/hass_frontend")
