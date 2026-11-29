"""Tests for per-user request limits in a rolling one-minute window."""
from types import SimpleNamespace

import pytest

from nexa_render_mcp.security import rate_limit
from nexa_render_mcp.security.rate_limit import RateLimiter


@pytest.fixture
def clock(monkeypatch):
    """Replace time.monotonic in rate_limit; tests advance time explicitly."""
    clock_state = {"t": 1000.0}
    monkeypatch.setattr(rate_limit, "time", SimpleNamespace(monotonic=lambda: clock_state["t"]))
    return clock_state


pytestmark = pytest.mark.usefixtures("clock")


def test_allows_up_to_limit_and_blocks_next_request():
    limiter = RateLimiter(requests_per_minute=3)

    assert [limiter.allow("ana") for _ in range(3)] == [True, True, True]
    assert limiter.allow("ana") is False


def test_users_have_independent_limits():
    limiter = RateLimiter(requests_per_minute=2)

    assert [limiter.allow("ana") for _ in range(2)] == [True, True]
    assert limiter.allow("ana") is False
    assert [limiter.allow("bob") for _ in range(2)] == [True, True]
    assert limiter.allow("bob") is False


def test_allows_request_again_after_one_minute(clock):
    limiter = RateLimiter(requests_per_minute=2)
    assert limiter.allow("ana") is True
    assert limiter.allow("ana") is True
    assert limiter.allow("ana") is False

    clock["t"] += 30
    assert limiter.allow("ana") is False  # Still inside the window.

    clock["t"] += 31  # 61 seconds after the first attempts.
    assert limiter.allow("ana") is True


def test_sliding_window_releases_one_slot_at_a_time(clock):
    limiter = RateLimiter(requests_per_minute=2)
    assert limiter.allow("ana") is True  # t=1000
    clock["t"] = 1030
    assert limiter.allow("ana") is True  # t=1030
    assert limiter.allow("ana") is False  # Window is full.

    clock["t"] = 1061  # Only the request from t=1000 expires.
    assert limiter.allow("ana") is True
    assert limiter.allow("ana") is False  # Requests at 1030 and 1061 are still in the window.
