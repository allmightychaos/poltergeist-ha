"""Common test settings."""

import pytest
import pytest_socket


# On Windows even the event loop needs sockets, which the HA test package blocks.
# The block is switched off; only connections to localhost stay allowed.
pytest_socket.disable_socket = lambda **kwargs: None


@pytest.hookimpl(trylast=True)
def pytest_runtest_setup(item):
    pytest_socket.socket_allow_hosts(["127.0.0.1", "127.0.0.2"], allow_unix_socket=True)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield
