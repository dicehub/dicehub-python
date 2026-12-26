"""Request mapping for the optional REST v1 reads."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from dicehub import AsyncClient, Client, ConfigurationError
from dicehub._core.async_graphql import AsyncGraphQLTransport
from dicehub._core.graphql import GraphQLTransport
from dicehub._core.rest_v1 import AsyncRestReadExecutor, RestRead, RestReadExecutor, rest_request

_READ = RestRead("groups/{groupId}/items", BaseModel, query=("searchFilter",))
_ORIGIN: dict[str, Any] = {"base_url": "https://dicehub.test", "api_key": "test-api-key"}


@pytest.mark.parametrize(
    "variables",
    [
        {"groupId": "1"},
        {"searchFilter": "wind"},
        {"groupId": "1", "searchFilter": "wind", "userId": "7"},
    ],
    ids=["missing-query", "missing-id", "unknown"],
)
def test_request_needs_exactly_the_mapped_values(variables: dict[str, object]) -> None:
    with pytest.raises(ConfigurationError, match="does not support these request values"):
        rest_request(_READ, variables)


@pytest.mark.parametrize("value", ["", ".", "..", "1/2", "1/../2", "1?x=1", "1#x", "%2e", "1\n", 1])
def test_path_accepts_only_ids(value: object) -> None:
    with pytest.raises(ConfigurationError, match=r"^The REST request ID is invalid\.$"):
        rest_request(_READ, {"groupId": value, "searchFilter": None})


@pytest.mark.parametrize("value", [1.5, float("nan"), b"wind", {"name": "wind"}, [1.5]])
def test_query_rejects_values_without_a_rest_form(value: object) -> None:
    with pytest.raises(ConfigurationError, match=r"^The REST request value is invalid\.$"):
        rest_request(_READ, {"groupId": "1", "searchFilter": value})


@pytest.mark.parametrize(
    ("variables", "expected"),
    [
        ({"includeInherited": True}, "created_at"),
        ({"includeInherited": False}, "team_id"),
        ({"includeInherited": True, "deduplicate": False}, "created_at"),
        ({"includeInherited": True, "deduplicate": True}, "team_id"),
        ({"includeInherited": False, "deduplicate": False}, "team_id"),
    ],
)
def test_member_order_changes_when_one_member_can_have_more_rows(
    variables: dict[str, object], expected: str
) -> None:
    read = RestRead("teams", BaseModel, query=tuple(variables), member_order="team_id")

    _, params = rest_request(read, variables)

    assert params[-2:] == (("orderBy", expected), ("order", "ASC"))


def test_executors_keep_the_time_limit_of_a_read() -> None:
    reads = {"GetItem": RestRead("items/{itemId}", BaseModel)}
    call: dict[str, Any] = {
        "operation_name": "GetItem",
        "query": "",
        "variables": {"itemId": "1"},
        "timeout_cap": 3,
    }
    timeouts: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        timeouts.append(request.extensions["timeout"]["read"])
        raise httpx.ReadTimeout("timeout", request=request)

    options: dict[str, Any] = {**_ORIGIN, "transport": httpx.MockTransport(handler)}
    with pytest.raises(Exception, match="timed out"):
        RestReadExecutor(GraphQLTransport(**options), reads).execute(**call)
    with pytest.raises(Exception, match="timed out"):
        asyncio.run(AsyncRestReadExecutor(AsyncGraphQLTransport(**options), reads).execute(**call))

    assert timeouts == [3, 3]


@pytest.mark.parametrize("client_type", [Client, AsyncClient])
@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"api_protocol": "rest_v2"}, 'no longer supported.*read_api="rest_v1"'),
        ({"project_reads": "rest_v2"}, 'no longer supported.*read_api="rest_v1"'),
        ({"read_api": "rest_v2"}, 'must be "graphql" or "rest_v1"'),
        ({"read_api": None}, 'must be "graphql" or "rest_v1"'),
    ],
)
def test_clients_reject_unsupported_read_options(
    client_type: Any, options: dict[str, object], message: str
) -> None:
    with pytest.raises(ConfigurationError, match=message):
        client_type(**_ORIGIN, **options)


def test_closed_clients_do_not_send_a_read() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("A closed client sent a request.")

    options: dict[str, Any] = {
        **_ORIGIN,
        "read_api": "rest_v1",
        "transport": httpx.MockTransport(handler),
    }
    client = Client(**options)
    client.close()
    with pytest.raises(ConfigurationError, match="closed"):
        client.projects.get(project_id="1")

    async def closed_client() -> None:
        async_client = AsyncClient(**options)
        await async_client.aclose()
        with pytest.raises(ConfigurationError, match="closed"):
            await async_client.projects.get(project_id="1")

    asyncio.run(closed_client())
