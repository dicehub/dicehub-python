from __future__ import annotations

from secrets import token_urlsafe

import httpx
import pytest

from dicehub import NamespacePermission, ProtocolError
from tests.contract._graphql import session_client as _client
from tests.contract._graphql import status as _status
from tests.contract._mutations import unknown_outcome
from tests.contract.test_api_keys import _api_key

_ISSUED_VALUE = token_urlsafe()


@pytest.mark.parametrize(
    ("operation", "failure"),
    [
        ("create", "transport"),
        ("create", "http"),
        ("create", "graphql"),
        ("create", "protocol"),
        ("update", "transport"),
        ("delete", "transport"),
        ("delete", "protocol"),
    ],
)
def test_mutation_ambiguity_is_not_retried_or_leaked(
    operation: str,
    failure: str,
) -> None:
    with unknown_outcome(_client, failure) as client:
        if operation == "create":
            client.api_keys.create(
                namespace_id="42",
                name="ci agent",
                permissions=[NamespacePermission.VIEW_USER_PROFILE],
            )
        elif operation == "update":
            client.api_keys.update(namespace_id="42", api_key_id="91", name="ci agent")
        else:
            client.api_keys.delete(api_key_id="91")


def test_update_success_without_metadata_has_unknown_outcome() -> None:
    missing = {"data": {"apiKeys": {"updateApiKey": {"status": _status(), "apiKey": None}}}}
    with unknown_outcome(_client, missing) as client:
        client.api_keys.update(namespace_id="42", api_key_id="91", name="ci agent")


@pytest.mark.parametrize(
    "api_key",
    [
        None,
        {**_api_key(), "value": None},
        {**_api_key(apiKeyId=91), "value": _ISSUED_VALUE},
        {**_api_key(), "value": _ISSUED_VALUE, "digest": "must-not-be-accepted"},
        {**_api_key(name="ci/agent"), "value": _ISSUED_VALUE},
        {**_api_key(permissions=["UNKNOWN"]), "value": _ISSUED_VALUE},
        {**_api_key(status="REVOKED"), "value": _ISSUED_VALUE},
        {**_api_key(createdAt=None), "value": _ISSUED_VALUE},
    ],
)
def test_create_rejects_incompatible_success_payload(api_key: object) -> None:
    result = {"data": {"apiKeys": {"createApiKey": {"status": _status(), "apiKey": api_key}}}}
    with unknown_outcome(_client, result, private=_ISSUED_VALUE) as client:
        client.api_keys.create(
            namespace_id="42",
            name="ci agent",
            permissions=[NamespacePermission.VIEW_USER_PROFILE],
        )


@pytest.mark.parametrize(
    "secret",
    ["contains space", "line\nbreak", "snowman-\N{SNOWMAN}", "\x1b[2J"],
)
def test_create_rejects_unsafe_secret_without_reflecting_it(secret: str) -> None:
    payload = {"status": _status(), "apiKey": {**_api_key(), "value": secret}}
    result = {"data": {"apiKeys": {"createApiKey": payload}}}
    with unknown_outcome(_client, result, private=secret) as client:
        client.api_keys.create(
            namespace_id="42",
            name="ci agent",
            permissions=[NamespacePermission.VIEW_USER_PROFILE],
        )


@pytest.mark.parametrize(
    "api_keys",
    [
        None,
        [{**_api_key(), "value": None}],
        [_api_key(name=None)],
        [_api_key(apiKeyId="01")],
        [_api_key(name="\x1b[2J")],
        [_api_key(prefix="bad prefix")],
        [_api_key(permissions=["VIEW_RUN_INFO", "VIEW_RUN_INFO"])],
        [_api_key(lastUsedAt="not-a-timestamp")],
        [_api_key(expiresAt="0001-01-01T00:00:00+14:00")],
    ],
)
def test_list_rejects_incompatible_success_payload(api_keys: object) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "data": {
                    "apiKeys": {
                        "listApiKeys": {
                            "status": _status(),
                            "apiKeys": api_keys,
                        }
                    }
                }
            },
            request=request,
        )
    )

    with _client(transport) as client, pytest.raises(ProtocolError):
        client.api_keys.list(namespace_id="42")
