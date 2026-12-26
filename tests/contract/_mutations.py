"""Shared failure injection and invariants for GraphQL mutations."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager

import httpx
import pytest

from dicehub import Client, MutationOutcomeUnknownError


@contextmanager
def unknown_outcome(
    client_factory: Callable[[httpx.MockTransport], Client],
    failure: str | Mapping[str, object],
    *,
    private: str | None = None,
) -> Iterator[Client]:
    """Exercise one real SDK call. A failed write must be private and never retried."""
    calls = 0
    markers = {"sentinel"}
    if private is not None:
        markers.add(private)

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if "authorization" in request.headers:
            markers.add(request.headers["authorization"].removeprefix("Bearer "))
        else:
            markers.add(request.headers["cookie"].removeprefix("_dicehub_session="))
        if isinstance(failure, Mapping):
            return httpx.Response(200, json=dict(failure))
        if failure == "transport":
            raise httpx.ConnectError("sentinel transport details", request=request)
        if failure == "timeout":
            raise httpx.ReadTimeout("sentinel timeout details", request=request)
        if failure == "http":
            return httpx.Response(503, text="sentinel server body")
        if failure == "graphql":
            return httpx.Response(200, json={"errors": [{"message": "sentinel details"}]})
        if failure == "protocol":
            return httpx.Response(200, json={"data": {"unexpected": "sentinel"}})
        if failure == "invalid_json":
            return httpx.Response(200, content=b"not-json sentinel")
        pytest.fail(f"Unknown test failure type {failure!r}")

    with (
        client_factory(httpx.MockTransport(handle)) as client,
        pytest.raises(MutationOutcomeUnknownError) as caught,
    ):
        yield client

    assert calls == 1
    error = caught.value
    assert error.code == "MUTATION_OUTCOME_UNKNOWN"
    assert error.retryable is False
    assert error.as_dict() == {"code": error.code, "message": str(error), "retryable": False}
    assert all(marker not in str(error) for marker in markers)
    assert error.__context__ is None
    assert error.__cause__ is None
