from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError
from tests.unit._validation import SORTABLE_FIELDS, reject_fields


def test_list_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests, api_client.projects.list, {**SORTABLE_FIELDS, "group_id": "01", "user_id": "user"}
    )


def test_get_validates_project_id_before_transport(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.projects.get(project_id="01")


def test_get_by_route_rejects_relative_routes(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.projects.get_by_route(route="ros/project")
