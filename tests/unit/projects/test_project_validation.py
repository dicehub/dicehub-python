from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError


@pytest.mark.parametrize(
    "kwargs",
    [
        {"group_id": "01"},
        {"user_id": "user"},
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
        api_client.projects.list(**kwargs)  # type: ignore[arg-type]


def test_get_validates_project_id_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.projects.get(project_id="01")


def test_get_by_route_rejects_relative_routes(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.projects.get_by_route(route="ros/project")
