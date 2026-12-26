"""Check each field against the same valid call and transport guard."""

from __future__ import annotations

from collections.abc import Callable, Mapping

import pytest

from dicehub import ConfigurationError

# Domain tests prove the service validates each argument before HTTP. The
# complete input classes and limits live in test_validation.py.
LIST_FIELDS = {
    "search_filter": "bad\nfilter",
    "offset": 2**53,
    "limit": 51,
    "cursor": "bad cursor",
    "order": "ASC",
}
SORTABLE_FIELDS = {**LIST_FIELDS, "order_by": "name"}

# Require the error to identify the argument under test. An invalid default or
# a missing credential must not make all of a method's checks pass.
_LABELS = {
    "limit": "page size",
    "order": "sort order",
    "order_by": "order field",
    "parent_id": "parent group id",
    "to_group_id": "target group id",
    "is_published": "publication filter",
    "include_descendants": "include-descendants",
    "include_inherited": "membership flags",
    "deduplicate": "membership flags",
}


def reject_fields(
    subtests: pytest.Subtests,
    method: Callable[..., object],
    invalid: Mapping[str, object],
    **valid: object,
) -> None:
    """Replace one keyword at a time. Identify failures without printing input values."""
    for field, value in invalid.items():
        label = _LABELS.get(field, field.replace("_", " "))
        with (
            subtests.test(field=field),
            pytest.raises(ConfigurationError, match=rf"(?i)\b{label}\b"),
        ):
            method(**{**valid, field: value})
