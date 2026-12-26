from __future__ import annotations

import asyncio
import json
import secrets
from typing import Literal

import httpx
import pytest

from dicehub import AsyncClient, Client
from dicehub.errors import APIError, ConfigurationError, ProtocolError, SelectorResolutionError
from dicehub.users import MembershipCandidate

ReadApi = Literal["graphql", "rest_v1"]


def _response(read_api: ReadApi, candidates: list[tuple[str, str]]) -> httpx.Response:
    if read_api == "rest_v1":
        items = [
            {"userId": identifier, "username": username, "firstName": "Private", "avatarUrl": None}
            for identifier, username in candidates
        ]
        return httpx.Response(200, json=items)
    payload = {
        "status": {"succeeded": True, "error": None},
        "candidates": [
            {"userId": identifier, "username": username} for identifier, username in candidates
        ],
    }
    return httpx.Response(200, json={"data": {"users": {"searchMembershipCandidates": payload}}})


@pytest.mark.parametrize("read_api", ["graphql", "rest_v1"])
@pytest.mark.parametrize("size", [0, 2, 10])
def test_search_returns_only_scoped_candidate_ids_and_usernames(
    read_api: ReadApi, size: int
) -> None:
    items = [(str(i), f"ada_{i}") for i in range(1, size + 1)]
    calls = 0

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if read_api == "graphql":
            body = json.loads(request.content)
            assert body["operationName"] == "SearchMembershipCandidates"
            assert body["variables"] == {"namespaceId": "73", "searchFilter": "ada"}
            assert "ada" not in body["query"]
            for field in ("email", "firstName", "lastName", "avatarUrl"):
                assert field not in body["query"]
        else:
            assert request.method == "GET"
            assert request.url.path == "/api/v1/namespaces/73/membership-candidates"
            assert dict(request.url.params) == {"searchFilter": "ada"}
        return _response(read_api, items)

    expected = tuple(MembershipCandidate(user_id=i, username=name) for i, name in items)
    with Client(
        base_url="https://dicehub.test",
        api_key=secrets.token_urlsafe(),
        read_api=read_api,
        transport=httpx.MockTransport(handle),
    ) as client:
        assert (
            client.users.search_membership_candidates(namespace_id="73", search_filter=" ada ")
            == expected
        )

    async def perform() -> None:
        async with AsyncClient(
            base_url="https://dicehub.test",
            api_key=secrets.token_urlsafe(),
            read_api=read_api,
            transport=httpx.MockTransport(handle),
        ) as async_client:
            assert (
                await async_client.users.search_membership_candidates(
                    namespace_id="73", search_filter="ada"
                )
                == expected
            )

    asyncio.run(perform())
    assert calls == 2


@pytest.mark.parametrize("read_api", ["graphql", "rest_v1"])
def test_search_rejects_invalid_scope_and_query_before_transport(read_api: ReadApi) -> None:
    def forbidden(request: httpx.Request) -> httpx.Response:
        pytest.fail("No request expected")

    with Client(
        base_url="https://dicehub.test",
        api_key=secrets.token_urlsafe(),
        read_api=read_api,
        transport=httpx.MockTransport(forbidden),
    ) as client:
        with pytest.raises(ConfigurationError):
            client.users.search_membership_candidates(namespace_id="0", search_filter="ada")
        for value in ("", "     ", " ab ", "ada@example.test", "abc\n", "a" * 255):
            with pytest.raises(ConfigurationError):
                client.users.search_membership_candidates(namespace_id="73", search_filter=value)


@pytest.mark.parametrize("read_api", ["graphql", "rest_v1"])
@pytest.mark.parametrize(
    "items",
    [
        [("1", "ada")] * 11,
        [("0", "ada")],
        [("2", "ada\n")],
        [("3", "ada@example.test")],
    ],
)
def test_search_rejects_malformed_or_oversized_results(
    read_api: ReadApi, items: list[tuple[str, str]]
) -> None:
    with (
        Client(
            base_url="https://dicehub.test",
            api_key=secrets.token_urlsafe(),
            read_api=read_api,
            transport=httpx.MockTransport(lambda request: _response(read_api, items)),
        ) as client,
        pytest.raises(ProtocolError) as error,
    ):
        client.users.search_membership_candidates(namespace_id="73", search_filter="ada")
    assert "ada" not in str(error.value)


def test_denied_search_never_returns_candidates_or_server_details() -> None:
    payload = {
        "status": {"succeeded": False, "error": "private-detail"},
        "candidates": [{"userId": "7", "username": "hidden-user"}],
    }
    response = {"data": {"users": {"searchMembershipCandidates": payload}}}
    with (
        Client(
            base_url="https://dicehub.test",
            api_key=secrets.token_urlsafe(),
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=response)),
        ) as client,
        pytest.raises(APIError) as error,
    ):
        client.users.search_membership_candidates(namespace_id="73", search_filter="hidden")
    assert "private-detail" not in str(error.value.as_dict())
    assert "hidden-user" not in str(error.value.as_dict())


@pytest.mark.parametrize("read_api", ["graphql", "rest_v1"])
def test_exact_resolution_never_selects_a_prefix_match(read_api: ReadApi) -> None:
    with (
        Client(
            base_url="https://dicehub.test",
            api_key=secrets.token_urlsafe(),
            read_api=read_api,
            transport=httpx.MockTransport(lambda request: _response(read_api, [("7", "adam")])),
        ) as client,
        pytest.raises(SelectorResolutionError) as error,
    ):
        client.users.resolve_membership_candidate(namespace_id="73", username="ada")
    assert error.value.as_dict()["reason"] == "NOT_FOUND"
