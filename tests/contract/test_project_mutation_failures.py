from __future__ import annotations

import httpx
import pytest

from dicehub import APIError, AuthenticationError
from tests.contract._graphql import api_key_client as _client
from tests.contract._graphql import session_client as _session_client
from tests.contract._graphql import status as _status
from tests.contract._mutations import unknown_outcome


def test_create_success_without_project_has_unknown_outcome() -> None:
    missing = {"data": {"projects": {"createProject": {"status": _status(), "project": None}}}}
    with unknown_outcome(_session_client, missing) as client:
        client.projects.create(name="Demo", slug="demo")


def test_api_key_create_transport_failure_is_unknown_and_not_retried() -> None:
    with unknown_outcome(_client, "transport") as client:
        client.projects.create(name="Agent project", slug="agent-project")


@pytest.mark.parametrize("failure", ["transport", "http", "graphql", "protocol"])
def test_mutation_ambiguity_is_non_retryable_and_not_retried(failure: str) -> None:
    with unknown_outcome(_client, failure) as client:
        client.projects.delete(project_id="91")


@pytest.mark.parametrize(
    ("status_code", "server_error", "error_type"),
    [
        (401, None, AuthenticationError),
        (200, "AUTH_ERROR", AuthenticationError),
        (200, "SENTINEL", APIError),
    ],
)
def test_mutation_authentication_and_status_failures_stay_typed(
    status_code: int,
    server_error: str | None,
    error_type: type[AuthenticationError | APIError],
) -> None:
    calls = 0

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        status = _status(succeeded=False, error=server_error)
        result = {"data": {"projects": {"deleteProject": {"status": status}}}}
        return httpx.Response(status_code, json=result if server_error else None)

    with (
        _session_client(httpx.MockTransport(handle)) as client,
        pytest.raises(error_type) as caught,
    ):
        client.projects.delete(project_id="91")
    assert calls == 1
    assert "SENTINEL" not in str(caught.value)
