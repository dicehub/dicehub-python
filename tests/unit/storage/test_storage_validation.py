from __future__ import annotations

import io

import pytest

from dicehub import Client, ConfigurationError


# Resource tests cover the same imported ID/path validators; retain storage entry-point checks.
def test_transfer_rejects_invalid_namespace_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.storage.upload(
            namespace_id="01",
            path="file.bin",
            source=io.BytesIO(b"content"),
        )


@pytest.mark.parametrize("path", ["", "../escape"])
def test_transfer_rejects_unsafe_storage_paths(api_client: Client, path: str) -> None:
    with pytest.raises(ConfigurationError):
        api_client.storage.upload(
            namespace_id="101",
            path=path,
            source=io.BytesIO(b"content"),
        )


def test_transfer_rejects_non_binary_streams_and_invalid_limits(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.storage.upload(
            namespace_id="101",
            path="file.bin",
            source=object(),  # type: ignore[arg-type]
        )

    with pytest.raises(ConfigurationError):
        api_client.storage.download(
            namespace_id="101",
            path="file.bin",
            destination=object(),  # type: ignore[arg-type]
        )

    for max_bytes in (0, True):
        with pytest.raises(ConfigurationError):
            api_client.storage.upload(
                namespace_id="101",
                path="file.bin",
                source=io.BytesIO(b"content"),
                max_bytes=max_bytes,
            )


def test_file_helpers_require_path_like_arguments(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.storage.upload_file(
            namespace_id="101",
            path="file.bin",
            source_path=object(),  # type: ignore[arg-type]
        )

    with pytest.raises(ConfigurationError):
        api_client.storage.download_file(
            namespace_id="101",
            path="file.bin",
            destination_path=object(),  # type: ignore[arg-type]
        )
