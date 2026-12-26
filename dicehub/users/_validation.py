from __future__ import annotations

import re
from typing import Annotated

from pydantic import AfterValidator, Field

from dicehub._core import validation as _shared
from dicehub.errors import ConfigurationError

_MIN_USERNAME_LENGTH = 3
_MAX_USERNAME_LENGTH = 128
_USERNAME_PATTERN = re.compile(rf"[A-Za-z0-9_-]{{{_MIN_USERNAME_LENGTH},{_MAX_USERNAME_LENGTH}}}")
MAX_CANDIDATES = 10


def _candidate_username(value: str) -> str:
    if not value.isprintable() or not value.strip() or "@" in value:
        raise ValueError("invalid membership candidate username")
    return value


CandidateUserId = Annotated[str, Field(pattern=r"^[1-9][0-9]{0,255}$")]
CandidateUsername = Annotated[
    str, Field(min_length=1, max_length=_MAX_USERNAME_LENGTH), AfterValidator(_candidate_username)
]


def validated_namespace_id(value: str) -> str:
    return _shared.validated_id(
        value, "Membership namespace ID", message="Membership namespace ID is invalid."
    )


def validated_search_filter(value: str) -> str:
    if (
        not isinstance(value, str)
        or not value.isprintable()
        or "@" in value
        or not 3 <= len(value.strip()) <= 254
    ):
        raise ConfigurationError(
            "Membership search requires 3 to 254 printable characters without an @ sign."
        )
    return value.strip()


def validated_username(value: str) -> str:
    if not isinstance(value, str) or _USERNAME_PATTERN.fullmatch(value) is None:
        raise ConfigurationError(
            "Membership username must be 3 to 128 ASCII letters, digits, underscores, or hyphens."
        )
    return value
