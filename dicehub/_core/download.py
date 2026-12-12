"""Shared response checks for synchronous and asynchronous binary reads."""

from __future__ import annotations

import httpx

from dicehub.errors import HTTPError, ProtocolError

MediaTypes = str | frozenset[str] | None


def download_accept(expected: MediaTypes, require_complete: bool) -> str:
    if require_complete and expected:
        return expected if isinstance(expected, str) else ", ".join(sorted(expected, reverse=True))
    return "application/octet-stream, application/json"


def download_media_type(response: httpx.Response, require_complete: bool) -> str:
    if require_complete:
        if response.status_code != 200:
            raise HTTPError(response.status_code)
        # Repeated headers can otherwise hide an additional type behind a charset.
        for name in ("content-type", "content-length", "content-range", "content-encoding"):
            if len(response.headers.get_list(name)) > 1:
                raise ProtocolError("dicehub returned duplicate download headers.")
        if response.headers.get("content-encoding", "identity") != "identity":
            raise ProtocolError("dicehub returned an unsupported content encoding.")
    content_type: str = response.headers.get("content-type", "")
    return content_type.split(";", 1)[0].strip().lower()


def validate_download_type(media_type: str, expected: MediaTypes, content_label: str) -> None:
    if isinstance(expected, str):
        expected = frozenset({expected})
    if expected is not None and media_type not in expected:
        raise ProtocolError(f"dicehub returned an invalid {content_label} content type.")


def validate_complete_range(response: httpx.Response, downloaded: int) -> None:
    # Empty objects use the backend's full range "bytes 0--1/0".
    value = response.headers.get("content-range")
    if value is not None and value != f"bytes 0-{downloaded - 1}/{downloaded}":
        raise ProtocolError("dicehub returned an inconsistent content range.")
