"""Default the legacy suite to strict mode.

The plugin's default is advisory. These tests predate that change and assert
the old enforcement behavior, so they run under SANCAI_STRICT=1. Advisory-mode
coverage lives in test_advisory.py and opts out explicitly.
"""
import pytest


@pytest.fixture(autouse=True)
def legacy_strict(monkeypatch):
    monkeypatch.setenv("SANCAI_STRICT", "1")
