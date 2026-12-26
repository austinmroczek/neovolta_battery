"""Test fixtures."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load this integration."""


@pytest.fixture(autouse=True)
def fail_on_usage_warnings(caplog):
    """Fail if Home Assistant reports deprecated or incorrect API use."""
    yield
    reports = [
        record.getMessage()
        for when in ("setup", "call")
        for record in caplog.get_records(when)
        if "Detected that custom integration" in record.getMessage()
    ]
    assert not reports, reports
