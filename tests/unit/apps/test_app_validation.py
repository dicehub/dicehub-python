from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError


def test_list_rejects_invalid_project_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.list(project_id="01")


def test_get_rejects_invalid_app_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.get(app_id="01")


@pytest.mark.parametrize("field", ["project_id", "template_id"])
def test_create_rejects_invalid_ids(api_client: Client, field: str) -> None:
    arguments = {
        "project_id": "41",
        "template_id": "9",
        "name": "Agent app",
        field: "01",
    }
    with pytest.raises(ConfigurationError):
        api_client.apps.create(**arguments)


def test_create_rejects_invalid_name(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.create(project_id="41", template_id="9", name="ab")


def test_create_rejects_nul_description(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.create(
            project_id="41",
            template_id="9",
            name="Agent app",
            description="bad\0description",
        )


def test_update_requires_at_least_one_change(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.update(app_id="101")


def test_update_rejects_invalid_app_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.update(app_id="01", description="Updated")


def test_delete_rejects_invalid_app_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.delete(app_id="01")


def test_update_rejects_invalid_fields(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.update(app_id="101", name="ab")
    with pytest.raises(ConfigurationError):
        api_client.apps.update(app_id="101", description="bad\0description")


def test_get_by_route_rejects_invalid_route(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.get_by_route(route="relative")


@pytest.mark.parametrize(
    "values",
    [
        {"search_filter": "bad\nfilter"},
        {"offset": 2**53},
        {"limit": 51},
        {"cursor": "bad cursor"},
    ],
)
def test_list_rejects_invalid_filters_and_pagination(
    api_client: Client, values: dict[str, object]
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.list(project_id="41", **values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "values",
    [
        {"order_by": "name"},
        {"order": "ASC"},
        {"is_published": 1},
    ],
)
def test_list_rejects_untyped_enum_and_boolean_values(
    api_client: Client, values: dict[str, object]
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.apps.list(project_id="41", **values)  # type: ignore[arg-type]
