from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from typing import cast

import pytest
from pydantic import ValidationError

from dicehub import (
    ApiKey,
    ApiKeyStatus,
    ApiKeyValidityStatus,
    Client,
    ConfigurationError,
    NamespacePermission,
)
from dicehub.api_keys._validation import validated_name


def test_namespace_id_validation_happens_before_transport(session_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        session_client.api_keys.list(namespace_id="01")


def test_api_key_id_validation_happens_before_transport(session_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        session_client.api_keys.delete(api_key_id="01")


@pytest.mark.parametrize(
    "name",
    ["   ", "ci/agent", "ci\nagent", "x" * 121],
)
def test_name_validation_happens_before_transport(session_client: Client, name: str) -> None:
    with pytest.raises(ConfigurationError):
        session_client.api_keys.create(
            namespace_id="42",
            name=name,
            permissions=[NamespacePermission.VIEW_USER_PROFILE],
        )


def test_name_validation_matches_server_normalization_and_boundary() -> None:
    boundary_name = "x" * 120

    assert validated_name(f"  {boundary_name}  ") == boundary_name


def test_api_key_preserves_original_three_field_construction() -> None:
    api_key = ApiKey(api_key_id="91", name="ci agent", prefix="12345")

    assert api_key.permissions == ()
    assert api_key.created_at is None
    assert api_key.updated_at is None
    assert api_key.last_used_at is None
    assert api_key.status is ApiKeyStatus.ACTIVE
    assert api_key.not_before is None
    assert api_key.expires_at is None
    assert api_key.validity_status is ApiKeyValidityStatus.ACTIVE


@pytest.mark.parametrize(
    ("not_before", "expires_at"),
    [
        (datetime(2026, 8, 17, 9), None),
        (None, datetime(2026, 8, 17, 9, 0, 0, 1, tzinfo=timezone.utc)),
        (
            datetime(2026, 8, 18, tzinfo=timezone.utc),
            datetime(2026, 8, 17, tzinfo=timezone.utc),
        ),
        (
            datetime.min.replace(tzinfo=timezone(timedelta(hours=14))),
            None,
        ),
    ],
)
def test_validity_validation_happens_before_transport(
    session_client: Client,
    not_before: datetime | None,
    expires_at: datetime | None,
) -> None:
    with pytest.raises(ConfigurationError):
        session_client.api_keys.create(
            namespace_id="42",
            name="ci agent",
            permissions=[NamespacePermission.VIEW_USER_PROFILE],
            not_before=not_before,
            expires_at=expires_at,
        )


def test_public_api_key_rejects_naive_metadata_timestamp() -> None:
    with pytest.raises(ValidationError):
        ApiKey(
            api_key_id="91",
            name="ci agent",
            prefix="12345",
            created_at=datetime(2026, 8, 11, 9, 10, 11),
        )


@pytest.mark.parametrize(
    "permissions",
    [
        (),
        cast(Sequence[NamespacePermission], ["VIEW_USER_PROFILE"]),
        [
            NamespacePermission.VIEW_USER_PROFILE,
            NamespacePermission.VIEW_USER_PROFILE,
        ],
    ],
)
def test_permission_validation_happens_before_transport(
    session_client: Client,
    permissions: Sequence[NamespacePermission],
) -> None:
    with pytest.raises(ConfigurationError):
        session_client.api_keys.create(
            namespace_id="42",
            name="ci agent",
            permissions=permissions,
        )


@pytest.mark.parametrize(
    "operation",
    ["create", "list", "get", "list_permissions", "update", "delete"],
)
def test_known_api_key_identity_cannot_call_session_only_management(
    api_client: Client,
    operation: str,
) -> None:
    with pytest.raises(
        ConfigurationError, match="API-key administration requires session-cookie authentication"
    ):
        if operation == "create":
            api_client.api_keys.create(
                namespace_id="42",
                name="ci agent",
                permissions=[NamespacePermission.VIEW_USER_PROFILE],
            )
        elif operation == "list":
            api_client.api_keys.list(namespace_id="42")
        elif operation == "get":
            api_client.api_keys.get(namespace_id="42", api_key_id="91")
        elif operation == "list_permissions":
            api_client.api_keys.list_permissions(namespace_id="42")
        elif operation == "update":
            api_client.api_keys.update(
                namespace_id="42",
                api_key_id="91",
                name="ci agent",
            )
        else:
            api_client.api_keys.delete(api_key_id="91")
