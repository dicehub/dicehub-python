from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from dicehub import (
    Client,
    ConfigurationError,
    Template,
    TemplateTag,
)


def _template(*, created_at: datetime | None, updated_at: datetime | None) -> Template:
    return Template(
        template_id="91",
        name="OpenFOAM",
        slug="openfoam",
        description=None,
        client_type="openfoam",
        route="/templates/openfoam",
        image_path=None,
        icon_path=None,
        tags=(TemplateTag(tag_id="12", tag="CFD"),),
        created_at=created_at,
        updated_at=updated_at,
    )


def test_public_template_timestamps_are_normalized_to_utc() -> None:
    source_timezone = timezone(timedelta(hours=2))
    template = _template(
        created_at=datetime(2026, 8, 13, 12, tzinfo=source_timezone),
        updated_at=datetime(2026, 8, 13, 13, tzinfo=source_timezone),
    )

    assert template.created_at == datetime(2026, 8, 13, 10, tzinfo=timezone.utc)
    assert template.updated_at == datetime(2026, 8, 13, 11, tzinfo=timezone.utc)
    assert template.created_at.tzinfo is timezone.utc
    assert template.updated_at.tzinfo is timezone.utc


def test_public_template_rejects_naive_timestamps() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        _template(
            created_at=datetime(2026, 8, 13, 12),
            updated_at=datetime(2026, 8, 13, 13, tzinfo=timezone.utc),
        )


def test_get_rejects_invalid_template_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.templates.get(template_id="01")


def test_get_by_route_rejects_invalid_route(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.templates.get_by_route(route="relative")


@pytest.mark.parametrize(
    "values",
    [
        {"search_filter": "bad\nfilter"},
        {"offset": 2**53},
        {"limit": 51},
        {"cursor": "bad cursor"},
        {"tags": []},
        {"tags": "CFD"},
        {"tags": ["CFD", "CFD"]},
        {"tags": [""]},
        {"tags": ["bad\ntag"]},
        {"tags": ["x" * 257]},
        {"tags": [str(index) for index in range(51)]},
    ],
)
def test_list_rejects_invalid_filters_and_pagination(
    api_client: Client, values: dict[str, object]
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.templates.list(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "values",
    [
        {"template_type": "APP_TEMPLATE"},
        {"order_by": "name"},
        {"order": "ASC"},
    ],
)
def test_list_rejects_untyped_enum_values(api_client: Client, values: dict[str, object]) -> None:
    with pytest.raises(ConfigurationError):
        api_client.templates.list(**values)  # type: ignore[arg-type]
