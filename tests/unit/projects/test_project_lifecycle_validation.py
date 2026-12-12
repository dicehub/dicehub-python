from __future__ import annotations

from typing import Any

import pytest

from dicehub import Client, ConfigurationError


@pytest.mark.parametrize(
    "kwargs",
    [
        {"name": "ab", "slug": "case"},
        {"name": "Case", "slug": "ab"},
        {"name": "Case", "slug": "rös"},
        {"name": "Case", "slug": "x" * 129},
        {"name": "Case", "slug": "case", "group_id": "01"},
        {"name": "Case", "slug": "case", "description": "bad\0description"},
        {"name": "Case", "slug": "case", "visibility": "PRIVATE"},
    ],
)
def test_create_rejects_invalid_inputs(session_client: Client, kwargs: dict[str, Any]) -> None:
    with pytest.raises(ConfigurationError):
        session_client.projects.create(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"project_id": "91"},
        {"project_id": "01", "name": "Case"},
        {"project_id": "91", "name": "ab"},
        {"project_id": "91", "slug": "bad slug"},
        {"project_id": "91", "description": "bad\0description"},
        {"project_id": "91", "visibility": "PUBLIC"},
    ],
)
def test_update_rejects_noop_and_invalid_inputs(
    session_client: Client, kwargs: dict[str, Any]
) -> None:
    with pytest.raises(ConfigurationError):
        session_client.projects.update(**kwargs)


def test_move_rejects_invalid_project_id(session_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        session_client.projects.move(project_id="01", to_group_id="42")


def test_move_rejects_invalid_destination(session_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        session_client.projects.move(project_id="91", to_group_id="group")


def test_delete_rejects_invalid_project_id(session_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        session_client.projects.delete(project_id="-1")
