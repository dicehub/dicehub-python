from __future__ import annotations

import io
from typing import BinaryIO, cast

import pytest

from dicehub import Client, ConfigurationError
from dicehub.groups._validation import MAX_GROUP_AVATAR_BYTES
from tests.unit._validation import reject_fields


def test_top_level_create_validates_inputs_before_transport(
    session_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests,
        session_client.groups.create,
        {
            "name": "",
            "slug": "bad slug",
            "description": "bad\0description",
            "visibility": "PRIVATE",
        },
        name="Group",
        slug="valid-slug",
    )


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


def test_membership_list_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests,
        api_client.groups.list_user_members,
        {
            "group_id": "01",
            "include_inherited": 1,
            "deduplicate": "false",
            "search_filter": "bad\nfilter",
            "offset": True,
            "limit": 51,
            "cursor": "bad cursor",
        },
        group_id="73",
    )


def test_member_update_requires_a_change_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.update_member(group_id="73", member_id="7")


def test_member_add_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests,
        api_client.groups.add_member,
        {"group_id": "0", "member_id": "member", "role_id": "01", "visibility": "PUBLIC"},
        group_id="73",
        member_id="7",
        role_id="3",
    )
