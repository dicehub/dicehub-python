from __future__ import annotations

from enum import Enum
from typing import Any

import pytest

from dicehub._core import validation
from dicehub.errors import ConfigurationError


class _Mode(Enum):
    FIRST = "FIRST"


def test_enum_requires_its_declared_type() -> None:
    assert validation.validated_enum(_Mode.FIRST, _Mode, "mode") is _Mode.FIRST
    with pytest.raises(ConfigurationError, match=r"^Mode is invalid\.$"):
        validation.validated_enum("FIRST", _Mode, "mode")  # type: ignore[type-var]


def test_id_length_bounds() -> None:
    assert validation.validated_id("1", "project ID") == "1"
    longest = "9" * 256
    assert validation.validated_id(longest, "project ID") == longest
    with pytest.raises(ConfigurationError, match=r"^Template ID is invalid\.$"):
        validation.validated_id(longest + "0", "Template ID", message="Template ID is invalid.")


@pytest.mark.parametrize("value", ["", "0", "01", "+1", "1.0", " 1", "\u0661", 1])
def test_id_rejects_noncanonical_decimal(value: Any) -> None:
    with pytest.raises(ConfigurationError, match=r"^Project id is invalid\.$"):
        validation.validated_id(value, "project ID")


def test_optional_id_allows_only_none_or_a_valid_id() -> None:
    assert validation.validated_optional_id(None, "group ID") is None
    with pytest.raises(ConfigurationError, match=r"^Group id is invalid\.$"):
        validation.validated_optional_id("01", "group ID")


def test_route_accepts_root_and_preserves_server_paths_up_to_limit() -> None:
    assert validation.validated_route("/", "Project") == "/"
    route = "/rös//" + "x" * (16_384 - len("/rös//"))
    assert validation.validated_route(route, "Project") == route
    with pytest.raises(ConfigurationError):
        validation.validated_route(route + "x", "Project")


@pytest.mark.parametrize("value", ["relative", "/bad\0route", 1])
def test_route_requires_a_printable_absolute_path(value: Any) -> None:
    with pytest.raises(ConfigurationError, match=r"^Project route is invalid\.$"):
        validation.validated_route(value, "Project")


def test_minimum_name_length_depends_on_domain() -> None:
    assert validation.validated_name("x", "Group", min_length=1) == "x"
    assert validation.validated_name(" é ", "App", min_length=3) == " é "
    with pytest.raises(ConfigurationError):
        validation.validated_name("ab", "App", min_length=3)


def test_name_length_limit() -> None:
    longest = "x" * 128
    assert validation.validated_name(longest, "App", min_length=3) == longest
    with pytest.raises(ConfigurationError):
        validation.validated_name(longest + "x", "App", min_length=3)


@pytest.mark.parametrize("value", ["   ", "bad\nname", 1])
def test_name_requires_visible_text(value: Any) -> None:
    with pytest.raises(
        ConfigurationError, match=r"^App name must be 3 to 128 printable characters\.$"
    ):
        validation.validated_name(value, "App", min_length=3)


@pytest.mark.parametrize("value", ["", " role", "role ", "bad\nrole", 1])
def test_role_name_rejects_invalid_values(value: Any) -> None:
    with pytest.raises(
        ConfigurationError, match=r"^Group role name must be 1 to 128 printable characters\.$"
    ):
        validation.validated_role_name(value, "Group")


def test_role_name_length_bounds() -> None:
    assert validation.validated_role_name("x", "Group") == "x"
    longest = "x" * 128
    assert validation.validated_role_name(longest, "Group") == longest
    with pytest.raises(ConfigurationError):
        validation.validated_role_name(longest + "x", "Group")


def test_description_allows_newlines_but_rejects_nul() -> None:
    assert validation.validated_description(None, "Project") is None
    assert validation.validated_description("", "Project") == ""
    text = "line one\nline two"
    assert validation.validated_description(text, "Project") == text
    with pytest.raises(ConfigurationError, match=r"^Project description is invalid\.$"):
        validation.validated_description("bad\0description", "Project")


def test_description_rejects_non_string() -> None:
    with pytest.raises(ConfigurationError):
        validation.validated_description(1, "Project")  # type: ignore[arg-type]


def test_search_filter_limit_counts_characters() -> None:
    assert validation.validated_search_filter(None, "App") is None
    assert validation.validated_search_filter("", "App") == ""
    longest = "é" * 256
    assert validation.validated_search_filter(longest, "App") == longest
    with pytest.raises(ConfigurationError):
        validation.validated_search_filter(longest + "é", "App")


@pytest.mark.parametrize("value", ["bad\nfilter", 1])
def test_search_filter_requires_printable_text(value: Any) -> None:
    with pytest.raises(ConfigurationError, match=r"^App search filter is invalid\.$"):
        validation.validated_search_filter(value, "App")


@pytest.mark.parametrize(("boundary", "outside"), [(1, 0), (50, 51)])
def test_page_size_bounds(boundary: int, outside: int) -> None:
    assert validation.validated_page_size(boundary, "App") == boundary
    with pytest.raises(ConfigurationError, match=r"^App page size must be between 1 and 50\.$"):
        validation.validated_page_size(outside, "App")


@pytest.mark.parametrize("value", [True, 1.0])
def test_pagination_requires_integers(value: Any) -> None:
    with pytest.raises(ConfigurationError):
        validation.validated_page_size(value, "App")
    with pytest.raises(ConfigurationError):
        validation.validated_offset(value, "App")


@pytest.mark.parametrize(("boundary", "outside"), [(0, -1), (2**53 - 1, 2**53)])
def test_float_offset_bounds(boundary: int, outside: int) -> None:
    assert validation.validated_offset(boundary, "App") == boundary
    with pytest.raises(
        ConfigurationError, match=r"^App offset must be a non-negative safe integer\.$"
    ):
        validation.validated_offset(outside, "App")


def test_graphql_int_offset_has_its_own_boundary() -> None:
    assert validation.validated_offset(2**31 - 1, "Run", graphql_int=True) == 2**31 - 1
    assert validation.validated_offset(2**31, "App") == 2**31
    with pytest.raises(
        ConfigurationError, match=r"^Run offset must be a non-negative GraphQL integer\.$"
    ):
        validation.validated_offset(2**31, "Run", graphql_int=True)


def test_empty_cursor_is_allowed_only_in_ascii_mode() -> None:
    assert validation.validated_cursor("", "App") == ""
    with pytest.raises(ConfigurationError, match=r"^Resource cursor is invalid\.$"):
        validation.validated_cursor("", "Resource", printable=True)


@pytest.mark.parametrize("value", ["has space", "é"])
def test_printable_cursor_accepts_text_outside_visible_ascii(value: str) -> None:
    assert validation.validated_cursor(value, "Resource", printable=True) == value
    with pytest.raises(ConfigurationError, match=r"^App cursor is invalid\.$"):
        validation.validated_cursor(value, "App")


def test_visible_ascii_cursor_bounds() -> None:
    longest = "!" + "x" * 16_382 + "~"
    assert validation.validated_cursor(longest, "App") == longest
    with pytest.raises(ConfigurationError):
        validation.validated_cursor(longest + "x", "App")
    with pytest.raises(ConfigurationError):
        validation.validated_cursor("\x7f", "App")


@pytest.mark.parametrize("value", ["bad\ncursor", 1])
def test_printable_cursor_rejects_controls_and_non_strings(value: Any) -> None:
    with pytest.raises(ConfigurationError, match=r"^Resource cursor is invalid\.$"):
        validation.validated_cursor(value, "Resource", printable=True)
