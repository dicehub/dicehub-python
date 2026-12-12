from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError


@pytest.mark.parametrize(
    "kwargs",
    [
        {"user_id": "01"},
        {"parent_id": "group"},
        {"search_filter": "bad\nfilter"},
        {"offset": 2**53},
        {"limit": 51},
        {"cursor": "bad cursor"},
        {"order_by": "name"},
        {"order": "ASC"},
    ],
)
def test_list_validates_inputs_before_transport(
    api_client: Client, kwargs: dict[str, object]
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.list(**kwargs)  # type: ignore[arg-type]


def test_get_validates_group_id_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.get(group_id="01")


def test_get_by_route_rejects_relative_routes(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.get_by_route(route="dicehub/research")


def test_update_requires_at_least_one_change_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.update(group_id="73")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"group_id": "01", "name": "Updated group"},
        {"group_id": "73", "name": ""},
        {"group_id": "73", "slug": "ab"},
        {"group_id": "73", "slug": "a" * 129},
        {"group_id": "73", "slug": "gr\N{LATIN SMALL LETTER U WITH DIAERESIS}ppe"},
        {"group_id": "73", "description": "bad\0description"},
        {"group_id": "73", "visibility": "PUBLIC"},
    ],
)
def test_update_validates_inputs_before_transport(
    api_client: Client, kwargs: dict[str, object]
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.groups.update(**kwargs)  # type: ignore[arg-type]
