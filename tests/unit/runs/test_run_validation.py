from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from pydantic import ValidationError

from dicehub import Client, ConfigurationError
from dicehub.runs._validation import (
    MAX_RESULT_ARCHIVE_BYTES,
    MAX_RUN_WAIT_SECONDS,
    validated_enum_values,
    validated_machine_type_id,
    validated_optional_positive_count,
    validated_positive_count,
    validated_result_archive_limit,
    validated_uuid,
    validated_wait_settings,
)
from dicehub.runs.models import Run, RunState, RunType

RUN_ID = "12345678-1234-5678-9234-567812345678"


def _run(*, created_at: datetime, updated_at: datetime) -> Run:
    return Run(
        run_id=RUN_ID,
        namespace_id="101",
        name="test",
        state=RunState.RUNNING,
        run_type=RunType.REGULAR,
        created_at=created_at,
        updated_at=updated_at,
    )


def test_public_run_timestamps_are_normalized_to_utc() -> None:
    source_timezone = timezone(timedelta(hours=2))
    run = _run(
        created_at=datetime(2026, 8, 11, 12, tzinfo=source_timezone),
        updated_at=datetime(2026, 8, 11, 13, tzinfo=source_timezone),
    )

    assert run.created_at == datetime(2026, 8, 11, 10, tzinfo=timezone.utc)
    assert run.updated_at == datetime(2026, 8, 11, 11, tzinfo=timezone.utc)
    assert run.created_at.tzinfo is timezone.utc
    assert run.updated_at.tzinfo is timezone.utc


def test_public_run_rejects_naive_timestamps() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        _run(
            created_at=datetime(2026, 8, 11, 12),
            updated_at=datetime(2026, 8, 11, 13, tzinfo=timezone.utc),
        )


def test_uuid_is_canonicalized() -> None:
    value = "abcdefab-1234-5678-9234-567812345678"
    assert validated_uuid(value.upper(), "run ID") == value


@pytest.mark.parametrize(
    "value",
    [
        "x" * 36,
        RUN_ID.replace("-", ""),
        42,
    ],
)
def test_uuid_rejects_noncanonical_values(value: Any) -> None:
    with pytest.raises(ConfigurationError, match="Run id is invalid"):
        validated_uuid(value, "run ID")


def test_wait_settings_normalize_valid_numbers() -> None:
    assert validated_wait_settings(10, 0.1) == (10.0, 0.1)


@pytest.mark.parametrize(
    ("timeout_seconds", "poll_seconds"),
    [
        (0, 1),
        (float("nan"), 1),
        (float("inf"), 1),
        (True, 1),
        (10, 0),
        (10, 0.01),
        (10, 11),
        (MAX_RUN_WAIT_SECONDS + 1, 1),
    ],
)
def test_wait_settings_reject_unbounded_or_unsafe_values(
    timeout_seconds: Any,
    poll_seconds: Any,
) -> None:
    with pytest.raises(ConfigurationError):
        validated_wait_settings(timeout_seconds, poll_seconds)


@pytest.mark.parametrize(
    ("boundary", "outside"), [(1, 0), (MAX_RESULT_ARCHIVE_BYTES, MAX_RESULT_ARCHIVE_BYTES + 1)]
)
def test_result_archive_limit_bounds(boundary: int, outside: int) -> None:
    assert validated_result_archive_limit(boundary) == boundary
    with pytest.raises(ConfigurationError, match="between 1 byte and 2 GiB"):
        validated_result_archive_limit(outside)


@pytest.mark.parametrize("value", [True, 1.0])
def test_result_archive_limit_requires_integer(value: Any) -> None:
    with pytest.raises(ConfigurationError):
        validated_result_archive_limit(value)


@pytest.mark.parametrize(
    "values",
    [
        {"namespace_id": "01"},
        {"namespace_id": "101", "include_descendants": 0},
        {"namespace_id": "101", "limit": 51},
        {"namespace_id": "101", "offset": 2**31},
        {"namespace_id": "101", "cursor": "has space"},
    ],
)
def test_run_list_rejects_invalid_input_before_transport(
    api_client: Client, values: dict[str, Any]
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.runs.list(**values)


@pytest.mark.parametrize(
    "value",
    [[], "RUNNING", ["RUNNING"], [RunType.REGULAR]],
)
def test_invalid_state_filters_fail_closed(value: Any) -> None:
    with pytest.raises(ConfigurationError, match="Run states is invalid"):
        validated_enum_values(value, RunState, "run states")


def test_duplicate_filters_are_rejected() -> None:
    with pytest.raises(ConfigurationError, match="must not contain duplicates"):
        validated_enum_values(
            [RunState.RUNNING, RunState.RUNNING],
            RunState,
            "run states",
        )


def test_machine_type_id_length_boundary() -> None:
    value = "A_1" + "x" * 125
    assert validated_machine_type_id(value) == value
    with pytest.raises(ConfigurationError):
        validated_machine_type_id(value + "x")


@pytest.mark.parametrize(
    "value",
    ["", "dh-4x", "two words", "1local", "\N{LATIN SMALL LETTER A WITH DIAERESIS}", 1],
)
def test_machine_type_id_rejects_values_outside_the_server_identifier_contract(
    value: Any,
) -> None:
    with pytest.raises(ConfigurationError, match="Machine type ID is invalid"):
        validated_machine_type_id(value)


@pytest.mark.parametrize(("boundary", "outside"), [(1, 0), (2**31 - 1, 2**31)])
def test_run_counts_require_positive_graphql_integers(boundary: int, outside: int) -> None:
    assert validated_positive_count(boundary, "node count") == boundary
    with pytest.raises(ConfigurationError, match="positive GraphQL integer"):
        validated_positive_count(outside, "node count")


def test_only_optional_run_counts_accept_none() -> None:
    assert validated_optional_positive_count(None, "CPU count") is None
    with pytest.raises(ConfigurationError):
        validated_positive_count(None, "node count")  # type: ignore[arg-type]


@pytest.mark.parametrize("value", [True, 1.0])
def test_run_counts_require_integer(value: Any) -> None:
    with pytest.raises(ConfigurationError, match="positive GraphQL integer"):
        validated_positive_count(value, "node count")
