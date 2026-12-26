"""REST v1 request rules that the comparison with GraphQL does not cover."""

from __future__ import annotations

import io
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from dicehub import AsyncClient, Client, ConfigurationError
from tests.contract._graphql import status
from tests.contract._rest_v1 import CLIENT_TYPES, run_call
from tests.contract._rest_v1_openapi import checked_request, committed_extract

_CONTRACT = committed_extract()
_RESOURCE_ID = "a4d5fcbe-c20c-4a16-96d4-a5fb4da43347"

_EACH_PAGE = pytest.mark.parametrize(
    "page", [{}, {"offset": 1, "cursor": "next"}], ids=["first-page", "next-page"]
)

pytestmark = pytest.mark.parametrize("client_type", CLIENT_TYPES)


@pytest.mark.parametrize(
    ("credential", "header"),
    [
        ({"api_key": "test-api-key"}, ("authorization", "Bearer test-api-key")),
        ({"session_cookie": "test-session"}, ("cookie", "_dicehub_session=test-session")),
    ],
    ids=["api-key", "session"],
)
def test_reads_send_only_the_selected_credential_to_the_fixed_origin(
    client_type: type[Client] | type[AsyncClient],
    credential: dict[str, str],
    header: tuple[str, str],
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_CONTRACT["examples"]["projects/{projectId}"])

    run_call(
        client_type, handler, lambda client: client.projects.get(project_id="123"), **credential
    )

    (request,) = requests
    assert request.method == "GET"
    assert request.url == "https://dicehub.test/api/v1/projects/123"
    assert request.headers["accept"] == "application/json"
    assert request.headers["accept-encoding"] == "identity"
    names = {"authorization", "cookie"}
    assert [item for item in request.headers.items() if item[0] in names] == [header]


@_EACH_PAGE
@pytest.mark.parametrize(
    ("path", "read"),
    [
        (
            "projects/{projectId}/user-memberships",
            lambda client, page: client.projects.list_user_members(project_id="123", **page),
        ),
        (
            "groups/{groupId}/team-memberships",
            lambda client, page: client.groups.list_team_members(group_id="123", **page),
        ),
    ],
    ids=["users", "teams"],
)
def test_inherited_members_use_an_order_that_accepts_a_cursor(
    client_type: type[Client] | type[AsyncClient],
    path: str,
    read: Callable[[Any, dict[str, Any]], Any],
    page: dict[str, Any],
) -> None:
    orders: list[list[str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        documented, arguments = checked_request(request, _CONTRACT)
        assert documented == path
        assert arguments["includeInherited"] == ["true"]
        orders.append(arguments["orderBy"] + arguments["order"])
        return httpx.Response(200, json=_CONTRACT["examples"][path])

    run_call(client_type, handler, lambda client: read(client, page))

    assert orders == [["created_at", "ASC"]]


@_EACH_PAGE
@pytest.mark.parametrize(
    ("arguments", "expected"), [({}, "all"), ({"is_published": False}, "false")]
)
def test_app_list_always_sends_the_publication_filter(
    client_type: type[Client] | type[AsyncClient],
    arguments: dict[str, Any],
    expected: str,
    page: dict[str, Any],
) -> None:
    filters: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        _, sent = checked_request(request, _CONTRACT)
        filters.extend(sent["isPublished"])
        info = {"offset": int(sent["offset"][0]), "count": 0, "cursor": "next"}
        return httpx.Response(200, json={"apps": [], "info": info})

    run_call(
        client_type,
        handler,
        lambda client: client.apps.list(project_id="456", **arguments, **page),
    )

    assert filters == [expected]


def test_api_key_list_reads_the_next_page(client_type: type[Client] | type[AsyncClient]) -> None:
    key = _CONTRACT["examples"]["namespaces/{namespaceId}/api-keys"][0]
    pages = {
        None: [{**key, "apiKeyId": str(number)} for number in range(30, 10, -1)],
        "11": [{**key, "apiKeyId": "10"}],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        _, arguments = checked_request(request, _CONTRACT)
        (before,) = arguments.get("beforeApiKeyId", [None])
        return httpx.Response(200, json=pages.pop(before))

    keys = run_call(client_type, handler, lambda client: client.api_keys.list(namespace_id="123"))

    assert [item.api_key_id for item in keys] == [str(number) for number in range(30, 9, -1)]


def test_url_that_is_too_long_fails_before_http(
    client_type: type[Client] | type[AsyncClient],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("The request reached the transport.")

    with pytest.raises(ConfigurationError, match="too long") as caught:
        run_call(
            client_type,
            handler,
            lambda client: client.projects.get_by_route(route="/" + "日本" * 8191),
        )

    assert "日本" not in str(caught.value)
    assert caught.value.__context__ is None


def test_writes_and_resource_text_stay_on_graphql(
    client_type: type[Client] | type[AsyncClient],
) -> None:
    long_text = "x" * 100_000
    data = {
        "UpdateProject": {"projects": {"updateProject": {"status": status()}}},
        "GetResourceText": {
            "resources": {"getTextContent": {"status": status(), "content": long_text}}
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert (request.method, request.url.path) == ("POST", "/api/graphql/")
        operation = json.loads(request.content)["operationName"]
        return httpx.Response(200, json={"data": data.pop(operation)})

    run_call(
        client_type,
        handler,
        lambda client: client.projects.update(project_id="123", name="Updated"),
    )
    text = run_call(
        client_type,
        handler,
        lambda client: client.resources.get_text(resource_id=_RESOURCE_ID),
    )

    assert text == long_text
    assert not data


def test_config_file_transfers_stay_available(
    client_type: type[Client] | type[AsyncClient],
) -> None:
    files: dict[str, bytes] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "PUT":
            files[request.url.path] = request.read()
            return httpx.Response(200, json={"status": status()})
        return httpx.Response(200, content=files[request.url.path])

    destination = io.BytesIO()
    file = {"config_id": "301", "path": "mesh/file.bin"}
    run_call(
        client_type,
        handler,
        lambda client: client.configs.upload_file(**file, source=io.BytesIO(b"solid")),
    )
    size = run_call(
        client_type,
        handler,
        lambda client: client.configs.download_file(**file, destination=destination),
    )

    assert (size, destination.getvalue()) == (5, b"solid")
