"""Untrusted REST v1 responses keep the public error contract of the SDK."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from dicehub import (
    APIError,
    AsyncClient,
    AuthenticationError,
    Client,
    DiceHubError,
    HTTPError,
    ProtocolError,
    TransportError,
)
from tests.contract._rest_v1 import CLIENT_TYPES, run_call
from tests.contract._rest_v1_openapi import committed_extract

_EXAMPLES = committed_extract()["examples"]
_PROJECT = _EXAMPLES["projects/{projectId}"]
_PRIVATE = "sentinel-private-detail"
_JSON = {"content-type": "application/json"}
_NULL: dict[str, Any] = {"content": b"null", "headers": _JSON}
_MIB = 1024 * 1024


def _get_project(client: Any) -> Any:
    return client.projects.get(project_id="123")


def _failure(
    client_type: type[Client] | type[AsyncClient],
    respond: Callable[[httpx.Request], httpx.Response],
    call: Callable[[Any], Any],
) -> DiceHubError:
    """Return the error of one failed read. It must be private, and must have no second request."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return respond(request)

    with pytest.raises(DiceHubError) as caught:
        run_call(client_type, handler, call)

    error = caught.value
    assert len(requests) == 1
    assert _PRIVATE not in f"{error!r} {json.dumps(error.as_dict())}"
    assert error.__context__ is None
    assert error.__cause__ is None
    return error


@pytest.mark.parametrize("client_type", CLIENT_TYPES)
@pytest.mark.parametrize(
    ("status", "content", "error_type"),
    [
        (400, {"json": {"error": "BAD_PARAMETERS", "detail": _PRIVATE}}, APIError),
        (400, {"json": {"error": _PRIVATE}}, APIError),
        (403, {"json": {"error": "PERMISSIONS_ERROR"}}, APIError),
        (404, {"json": {"error": "NOT_FOUND_ERROR"}}, APIError),
        (429, {"json": {"error": "RATE_LIMIT_EXCEEDED"}}, APIError),
        (403, {"json": {"error": "AUTH_ERROR"}}, AuthenticationError),
        (403, {"json": {"detail": _PRIVATE}}, AuthenticationError),
        (403, {"html": _PRIVATE}, AuthenticationError),
        (401, {}, AuthenticationError),
        (302, {"headers": {"location": f"https://other.test/{_PRIVATE}"}}, HTTPError),
        (404, {"text": "Not Found"}, HTTPError),
        (404, {"json": [_PRIVATE]}, HTTPError),
        (400, {"content": _PRIVATE, "headers": _JSON}, HTTPError),
        (500, {"json": {"error": _PRIVATE}}, HTTPError),
        (503, {"html": _PRIVATE}, HTTPError),
    ],
)
def test_error_status_has_the_same_error_type_as_graphql(
    client_type: type[Client] | type[AsyncClient],
    status: int,
    content: dict[str, Any],
    error_type: type[DiceHubError],
) -> None:
    error = _failure(client_type, lambda _: httpx.Response(status, **content), _get_project)

    assert type(error) is error_type
    if isinstance(error, HTTPError):
        assert error.status_code == status


@pytest.mark.parametrize("client_type", CLIENT_TYPES)
@pytest.mark.parametrize("failure", [httpx.ConnectError, httpx.ReadTimeout, httpx.ReadError])
def test_transport_failure_is_not_retried(
    client_type: type[Client] | type[AsyncClient], failure: type[httpx.RequestError]
) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        raise failure(_PRIVATE, request=request)

    assert type(_failure(client_type, respond, _get_project)) is TransportError


@pytest.mark.parametrize("client_type", CLIENT_TYPES)
@pytest.mark.parametrize(
    "content",
    [
        pytest.param({"content": _PRIVATE, "headers": _JSON}, id="not-json"),
        pytest.param({"content": b"\xff", "headers": _JSON}, id="not-utf-8"),
        pytest.param({"html": _PRIVATE}, id="html"),
        pytest.param({"content": json.dumps(_PROJECT).encode()}, id="no-media-type"),
        pytest.param(
            {"json": _PROJECT, "headers": {"content-encoding": "br"}}, id="content-encoding"
        ),
        pytest.param({"json": [_PROJECT]}, id="list"),
        pytest.param(_NULL, id="null"),
        pytest.param({"json": {**_PROJECT, "projectId": 123}}, id="number-for-text"),
        pytest.param({"json": {**_PROJECT, "visibility": _PRIVATE}}, id="unknown-enum-value"),
        pytest.param(
            {"json": {name: value for name, value in _PROJECT.items() if name != "description"}},
            id="missing-nullable-field",
        ),
        pytest.param(
            {"content": b'{"number":' + b"9" * 5000 + b"}", "headers": _JSON}, id="long-number"
        ),
        pytest.param(
            {"content": b"[" * 100_000 + b"]" * 100_000, "headers": _JSON}, id="deep-nesting"
        ),
        pytest.param({"json": {**_PROJECT, "extra": "x" * 4 * _MIB}}, id="too-large"),
    ],
)
def test_invalid_response_is_a_protocol_error(
    client_type: type[Client] | type[AsyncClient], content: dict[str, Any]
) -> None:
    error = _failure(client_type, lambda _: httpx.Response(200, **content), _get_project)

    assert type(error) is ProtocolError


@pytest.mark.parametrize("client_type", CLIENT_TYPES)
def test_page_with_a_cursor_that_is_too_long_is_a_protocol_error(
    client_type: type[Client] | type[AsyncClient],
) -> None:
    body = {"projects": [], "info": {"offset": 0, "count": 0, "cursor": _PRIVATE * 1000}}

    error = _failure(
        client_type, lambda _: httpx.Response(200, json=body), lambda client: client.projects.list()
    )

    assert type(error) is ProtocolError


@pytest.mark.parametrize("client_type", CLIENT_TYPES)
def test_missing_api_key_is_none(client_type: type[Client] | type[AsyncClient]) -> None:
    key = run_call(
        client_type,
        lambda _: httpx.Response(200, **_NULL),
        lambda client: client.api_keys.get(namespace_id="123", api_key_id="456"),
    )

    assert key is None


@pytest.mark.parametrize("client_type", CLIENT_TYPES)
def test_record_can_be_larger_than_the_graphql_limit(
    client_type: type[Client] | type[AsyncClient],
) -> None:
    body = {**_PROJECT, "extra": "x" * 3 * _MIB}

    project = run_call(client_type, lambda _: httpx.Response(200, json=body), _get_project)

    assert project.project_id == _PROJECT["projectId"]


@pytest.mark.parametrize("client_type", CLIENT_TYPES)
def test_config_text_can_be_larger_than_the_common_limit(
    client_type: type[Client] | type[AsyncClient],
) -> None:
    text = "x" * (5 * _MIB)

    received = run_call(
        client_type,
        lambda _: httpx.Response(200, json={"content": text}),
        lambda client: client.configs.get_text(config_id="123", path="mesh.txt"),
    )

    assert received == text


def test_cancellation_is_not_changed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        run_call(AsyncClient, handler, _get_project)
