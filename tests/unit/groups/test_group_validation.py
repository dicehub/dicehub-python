from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError
from tests.unit._validation import SORTABLE_FIELDS, reject_fields


def test_list_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests, api_client.groups.list, {**SORTABLE_FIELDS, "user_id": "01", "parent_id": "group"}
    )


def test_get_validates_group_id_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.get(group_id="01")


def test_get_by_route_rejects_relative_routes(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.get_by_route(route="dicehub/research")


def test_update_requires_at_least_one_change_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.update(group_id="73")


def test_update_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    with pytest.raises(ConfigurationError, match="Group id is invalid"):
        api_client.groups.update(group_id="01", name="Updated group")
    reject_fields(
        subtests,
        api_client.groups.update,
        {
            "name": "",
            "slug": "gr\N{LATIN SMALL LETTER U WITH DIAERESIS}ppe",
            "description": "bad\0description",
            "visibility": "PUBLIC",
        },
        group_id="73",
    )


@pytest.mark.parametrize("slug", ["ab", "a" * 129])
def test_update_rejects_invalid_slug_length(api_client: Client, slug: str) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.update(group_id="73", slug=slug)
