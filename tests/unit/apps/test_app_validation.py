from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError
from tests.unit._validation import SORTABLE_FIELDS, reject_fields


def test_list_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests,
        api_client.apps.list,
        {**SORTABLE_FIELDS, "project_id": "01", "is_published": 1},
        project_id="41",
    )


def test_create_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests,
        api_client.apps.create,
        {"project_id": "01", "template_id": "01", "name": "ab", "description": "bad\0description"},
        project_id="41",
        template_id="9",
        name="Agent app",
    )


def test_update_rejects_invalid_fields(api_client: Client, subtests: pytest.Subtests) -> None:
    with pytest.raises(ConfigurationError, match="App id is invalid"):
        api_client.apps.update(app_id="01", description="Updated")
    reject_fields(
        subtests,
        api_client.apps.update,
        {"name": "ab", "description": "bad\0description"},
        app_id="101",
    )


def test_get_rejects_invalid_app_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.get(app_id="01")


def test_update_requires_at_least_one_change(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.update(app_id="101")


def test_delete_rejects_invalid_app_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.delete(app_id="01")


def test_get_by_route_rejects_invalid_route(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.get_by_route(route="relative")
