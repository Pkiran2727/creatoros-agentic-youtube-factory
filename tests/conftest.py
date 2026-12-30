from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolated_test_workspace(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ensure unit tests never attempt to write to container-only /workspace on a developer host."""
    monkeypatch.setenv("WORKSPACE_DIR", str(tmp_path / "workspace"))
    monkeypatch.setenv("MEDIA_OUTPUT_DIR", str(tmp_path / "workspace" / "output"))
    # Clear lru_cache on get_settings if already imported
    from app.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    _ = os.getpid()
