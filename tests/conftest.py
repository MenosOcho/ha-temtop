"""Fixtures."""

import pytest


@pytest.fixture(autouse=True)
def _bluetooth(socket_enabled, mock_network, mock_get_source_ip, enable_bluetooth):
    """Mock the Bluetooth stack."""
