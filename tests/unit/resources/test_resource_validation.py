from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError
from dicehub.resources._validation import data_key
from tests.unit._validation import LIST_FIELDS, reject_fields

RESOURCE_ID = "12345678-1234-5678-9234-567812345678"


def test_list_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests,
        api_client.resources.list,
        {
            **LIST_FIELDS,
            "namespace_id": "01",
            "resource_type": "FILE",
            "recursive": 1,
            "cursor": "bad\ncursor",
        },
        namespace_id="101",
    )


@pytest.mark.parametrize("resource_id", [RESOURCE_ID[:-1], RESOURCE_ID.replace("-", "")])
def test_resource_id_must_be_a_canonical_uuid(api_client: Client, resource_id: str) -> None:
    with pytest.raises(ConfigurationError):
        api_client.resources.get(resource_id=resource_id)


@pytest.mark.parametrize(
    "path",
    [
        "/absolute",
        "trailing/",
        "nested/../escape",
        "a/./b",
        "a//b",
        "back\\slash",
        "bad\npath",
        "/".join(["x" * 255] * 4 + ["x"]),
    ],
)
def test_resource_paths_reject_traversal_controls_and_overlong_input(
    api_client: Client, path: str
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.resources.get_by_key(namespace_id="101", path=path)


def test_empty_listing_path_resolves_to_the_data_root() -> None:
    assert data_key("", allow_empty=True) == "data"


def test_text_write_rejects_oversized_or_invalid_utf8_content(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.resources.create_text(
            namespace_id="101",
            path="input.txt",
            content="x" * (2 * 1024 * 1024 + 1),
        )

    with pytest.raises(ConfigurationError, match="valid UTF-8"):
        api_client.resources.set_text(resource_id=RESOURCE_ID, content="\ud800")


def test_get_by_key_requires_a_nonempty_relative_path(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.resources.get_by_key(namespace_id="101", path="")
