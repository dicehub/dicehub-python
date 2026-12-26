from __future__ import annotations

import pytest

from dicehub import Client, ConfigurationError
from tests.unit._validation import reject_fields


def test_create_rejects_invalid_fields(session_client: Client, subtests: pytest.Subtests) -> None:
    reject_fields(
        subtests,
        session_client.projects.create,
        {
            "name": "ab",
            "slug": "rös",
            "group_id": "01",
            "description": "bad\0description",
            "visibility": "PRIVATE",
        },
        name="Case",
        slug="case",
    )


@pytest.mark.parametrize("slug", ["ab", "x" * 129])
def test_create_rejects_invalid_slug_length(session_client: Client, slug: str) -> None:
    with pytest.raises(ConfigurationError):
        session_client.projects.create(name="Case", slug=slug)


def test_update_requires_a_change(session_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        session_client.projects.update(project_id="91")


def test_update_rejects_invalid_fields(session_client: Client, subtests: pytest.Subtests) -> None:
    with pytest.raises(ConfigurationError, match="Project id is invalid"):
        session_client.projects.update(project_id="01", name="Case")
    reject_fields(
        subtests,
        session_client.projects.update,
        {
            "name": "ab",
            "slug": "bad slug",
            "description": "bad\0description",
            "visibility": "PUBLIC",
        },
        project_id="91",
    )


def test_move_rejects_invalid_ids(session_client: Client, subtests: pytest.Subtests) -> None:
    reject_fields(
        subtests,
        session_client.projects.move,
        {"project_id": "01", "to_group_id": "group"},
        project_id="91",
        to_group_id="42",
    )


def test_delete_rejects_invalid_project_id(session_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        session_client.projects.delete(project_id="-1")
