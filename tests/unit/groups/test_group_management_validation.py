from __future__ import annotations

import io
from typing import BinaryIO, cast

import pytest

from dicehub import Client, ConfigurationError
from dicehub.groups._validation import MAX_GROUP_AVATAR_BYTES


@pytest.mark.parametrize(
    "kwargs",
    [
        {"name": "", "slug": "valid-slug"},
        {"name": "Group", "slug": "bad slug"},
        {"name": "Group", "slug": "valid-slug", "description": "bad\0description"},
        {"name": "Group", "slug": "valid-slug", "visibility": "PRIVATE"},
    ],
)
def test_top_level_create_validates_inputs_before_transport(
    session_client: Client, kwargs: dict[str, object]
) -> None:
    with pytest.raises(ConfigurationError):
        session_client.groups.create(**kwargs)  # type: ignore[arg-type]


def test_subgroup_create_validates_parent_id_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.create(name="Group", slug="valid-slug", parent_id="01")


@pytest.mark.parametrize(
    "source",
    [
        io.BytesIO(b""),
        io.BytesIO(b"not-png"),
        io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"x" * MAX_GROUP_AVATAR_BYTES),
        cast(BinaryIO, object()),
    ],
)
def test_avatar_rejects_invalid_input_before_transport(
    api_client: Client, source: BinaryIO
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.set_avatar(group_id="73", source=source)


def test_avatar_rejects_text_and_read_errors_without_leaking_details(api_client: Client) -> None:
    class TextSource:
        def read(self, size: int) -> str:
            return "sentinel"

    class BrokenSource:
        def read(self, size: int) -> bytes:
            raise OSError("sentinel filesystem details")

    for source in (TextSource(), BrokenSource()):
        with pytest.raises(ConfigurationError) as captured:
            api_client.groups.set_avatar(group_id="73", source=cast(BinaryIO, source))
        assert "sentinel" not in str(captured.value)
        assert captured.value.__context__ is None


def test_avatar_rejects_a_stream_chunk_larger_than_requested(api_client: Client) -> None:
    class OversizedChunkSource:
        def read(self, size: int) -> bytes:
            return b"\x89PNG\r\n\x1a\n" + b"x" * MAX_GROUP_AVATAR_BYTES

    with pytest.raises(ConfigurationError, match="must not exceed 10 MiB"):
        api_client.groups.set_avatar(
            group_id="73",
            source=cast(BinaryIO, OversizedChunkSource()),
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"group_id": "01"},
        {"group_id": "73", "include_inherited": 1},
        {"group_id": "73", "deduplicate": "false"},
        {"group_id": "73", "search_filter": "bad\nfilter"},
        {"group_id": "73", "offset": True},
        {"group_id": "73", "limit": 51},
        {"group_id": "73", "cursor": "bad cursor"},
    ],
)
def test_membership_list_validates_inputs_before_transport(
    api_client: Client, kwargs: dict[str, object]
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.list_user_members(**kwargs)  # type: ignore[arg-type]


def test_member_update_requires_a_change_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.update_member(group_id="73", member_id="7")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"group_id": "0", "member_id": "7", "role_id": "3"},
        {"group_id": "73", "member_id": "member", "role_id": "3"},
        {"group_id": "73", "member_id": "7", "role_id": "01"},
        {
            "group_id": "73",
            "member_id": "7",
            "role_id": "3",
            "visibility": "PUBLIC",
        },
    ],
)
def test_member_add_validates_inputs_before_transport(
    api_client: Client, kwargs: dict[str, object]
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.add_member(**kwargs)  # type: ignore[arg-type]
