"""Clients for checks that must finish before the first HTTP request."""

from __future__ import annotations

import secrets
from collections.abc import Iterator

import httpx
import pytest

from dicehub import Client


def _forbidden(request: httpx.Request) -> httpx.Response:
    pytest.fail("Invalid input reached the transport.")


@pytest.fixture
def api_client() -> Iterator[Client]:
    with Client(
        base_url="https://dicehub.test",
        api_key=secrets.token_urlsafe(),
        transport=httpx.MockTransport(_forbidden),
    ) as client:
        yield client


@pytest.fixture
def session_client() -> Iterator[Client]:
    with Client(
        base_url="https://dicehub.test",
        session_cookie=secrets.token_urlsafe(),
        transport=httpx.MockTransport(_forbidden),
    ) as client:
        yield client
