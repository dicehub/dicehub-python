from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError
from dicehub.resources._validation import data_key

RESOURCE_ID = "12345678-1234-5678-9234-567812345678"


def test_namespace_id_must_be_a_positive_decimal_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.resources.list(namespace_id="01")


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


@pytest.mark.parametrize(
    "values",
    [
        {"resource_type": "FILE"},
        {"recursive": 1},
        {"order": "ASC"},
        {"offset": 2**53},
        {"limit": 51},
        {"cursor": "bad\ncursor"},
    ],
)
def test_resource_list_rejects_untyped_filters_and_invalid_pagination(
    api_client: Client,
    values: dict[str, object],
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.resources.list(namespace_id="101", **values)  # type: ignore[arg-type]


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
