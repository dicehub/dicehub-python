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

Protocol = Literal["graphql", "rest_v2"]


def _response(protocol: Protocol, candidates: list[tuple[str, str]]) -> httpx.Response:
    if protocol == "rest_v2":
        items = [
            {
                "user_id": identifier,
                "username": username,
                "first_name": "Private",
                "last_name": "Details",
                "avatar_url": None,
            }
            for identifier, username in candidates
        ]
        return httpx.Response(200, json={"items": items})
    payload = {
        "status": {"succeeded": True, "error": None},
        "candidates": [
            {"userId": identifier, "username": username} for identifier, username in candidates
        ],
    }
    return httpx.Response(200, json={"data": {"users": {"searchMembershipCandidates": payload}}})


@pytest.mark.parametrize("protocol", ["graphql", "rest_v2"])
@pytest.mark.parametrize("size", [0, 2, 10])
def test_search_returns_only_scoped_candidate_ids_and_usernames(
    protocol: Protocol, size: int
) -> None:
    items = [(str(i), f"ada_{i}") for i in range(1, size + 1)]
    calls = 0

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if protocol == "graphql":
            body = json.loads(request.content)
            assert body["operationName"] == "SearchMembershipCandidates"
            assert body["variables"] == {"namespaceId": "73", "searchFilter": "ada"}
            assert "ada" not in body["query"]
            for field in ("email", "firstName", "lastName", "avatarUrl"):
                assert field not in body["query"]
        else:
            assert request.method == "GET"
            assert request.url.path == "/api/v2/namespaces/73/membership-candidates"
            assert dict(request.url.params) == {"search": "ada"}
        return _response(protocol, items)

    expected = tuple(MembershipCandidate(user_id=i, username=name) for i, name in items)
    with Client(
        base_url="https://dicehub.test",
        api_key=secrets.token_urlsafe(),
        api_protocol=protocol,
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
            api_protocol=protocol,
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


@pytest.mark.parametrize("protocol", ["graphql", "rest_v2"])
def test_search_rejects_invalid_scope_and_query_before_transport(protocol: Protocol) -> None:
    def forbidden(request: httpx.Request) -> httpx.Response:
        pytest.fail("No request expected")

    with Client(
        base_url="https://dicehub.test",
        api_key=secrets.token_urlsafe(),
        api_protocol=protocol,
        transport=httpx.MockTransport(forbidden),
    ) as client:
        with pytest.raises(ConfigurationError):
            client.users.search_membership_candidates(namespace_id="0", search_filter="ada")
        for value in ("", "     ", " ab ", "ada@example.test", "abc\n", "a" * 255):
            with pytest.raises(ConfigurationError):
                client.users.search_membership_candidates(namespace_id="73", search_filter=value)


@pytest.mark.parametrize("protocol", ["graphql", "rest_v2"])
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
    protocol: Protocol, items: list[tuple[str, str]]
) -> None:
    with (
        Client(
            base_url="https://dicehub.test",
            api_key=secrets.token_urlsafe(),
            api_protocol=protocol,
            transport=httpx.MockTransport(lambda request: _response(protocol, items)),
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


@pytest.mark.parametrize("protocol", ["graphql", "rest_v2"])
def test_exact_resolution_never_selects_a_prefix_match(protocol: Protocol) -> None:
    with (
        Client(
            base_url="https://dicehub.test",
            api_key=secrets.token_urlsafe(),
            api_protocol=protocol,
            transport=httpx.MockTransport(lambda request: _response(protocol, [("7", "adam")])),
        ) as client,
        pytest.raises(SelectorResolutionError) as error,
    ):
        client.users.resolve_membership_candidate(namespace_id="73", username="ada")
    assert error.value.as_dict()["reason"] == "NOT_FOUND"
