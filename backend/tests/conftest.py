"""Shared test setup."""
import pytest

from app.security import throttle


@pytest.fixture(autouse=True)
def _reset_login_throttle():
    """The sign-in throttle lives in memory; start every test with a clean slate."""
    throttle._fails.clear()
    yield
    throttle._fails.clear()
