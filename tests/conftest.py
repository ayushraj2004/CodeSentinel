"""Shared test fixtures."""

import pytest

from codesentinel.config import Settings, get_settings


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    """Give every test clean settings.

    - removes any CodeSentinel env vars set on the developer's machine
    - runs from an empty temp dir so a real ``.env`` file is never picked up
    - clears the cached settings before and after the test
    """
    for field_name in Settings.model_fields:
        monkeypatch.delenv(field_name.upper(), raising=False)
    monkeypatch.chdir(tmp_path)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
