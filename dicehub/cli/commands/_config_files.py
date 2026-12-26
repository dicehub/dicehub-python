"""Local file and stdin handling for configuration commands."""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
from pathlib import Path

from dicehub.client import Client
from dicehub.configs._validation import _MAX_CONFIG_VALUE_UPDATES, _MAX_TEXT_BYTES
from dicehub.configs.models import ConfigValueUpdate
from dicehub.errors import ConfigurationError


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate update field.")
    return fields


def _read_update_bytes(source: str) -> bytes:
    if source == "-":
        if sys.stdin.isatty():
            raise ConfigurationError("Pipe JSON to --file - or supply a regular file.")
        return sys.stdin.buffer.read(_MAX_TEXT_BYTES + 1)

    if not stat.S_ISREG(os.lstat(source).st_mode):
        raise ConfigurationError("Config updates require a regular file or piped stdin.")

    def opener(path: str, flags: int) -> int:
        # A file can be replaced by a FIFO or symlink between the checks.
        return os.open(path, flags | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))

    with open(source, "rb", opener=opener) as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ConfigurationError("Config updates require a regular file or piped stdin.")
        return stream.read(_MAX_TEXT_BYTES + 1)


def read_updates(source: str) -> tuple[ConfigValueUpdate, ...]:
    try:
        data = _read_update_bytes(source)
        if len(data) > _MAX_TEXT_BYTES:
            raise ConfigurationError("The config update source must not exceed 2 MiB.")
        items = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_fields)
        if not isinstance(items, list) or not 1 <= len(items) <= _MAX_CONFIG_VALUE_UPDATES:
            raise ValueError("Invalid update batch.")
        updates = []
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("path"), list):
                raise ValueError("Invalid update path.")
            item["path"] = tuple(item["path"])
            updates.append(ConfigValueUpdate.model_validate(item))
        return tuple(updates)
    except OSError:
        error = "Could not read the config update source."
    except (ValueError, RecursionError):
        error = "Use a UTF-8 JSON array of 1 to 100 updates with a path array and a value."
    raise ConfigurationError(error)


def read_utf8(path: Path) -> str:
    content: str | None = None
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        pass
    if content is None:
        raise ConfigurationError("Could not read the UTF-8 config text source.")
    return content


def upload_file(client: Client, config_id: str, config_path: str, source: Path) -> int:
    size: int | None = None
    uploaded = False
    try:
        size = source.stat().st_size
        with source.open("rb") as stream:
            client.configs.upload_file(
                config_id=config_id,
                path=config_path,
                source=stream,
            )
        uploaded = True
    except OSError:
        pass
    if size is None or not uploaded:
        raise ConfigurationError("Could not read the config file source.")
    return size


def download_file(
    client: Client,
    config_id: str,
    config_path: str,
    destination: Path,
    overwrite: bool,
) -> int:
    if not destination.parent.is_dir():
        raise ConfigurationError("Config file destination directory does not exist.")
    if destination.exists() and not overwrite:
        raise ConfigurationError("Config file destination already exists; use --overwrite.")

    temporary_path: Path | None = None
    direct_destination_created = False
    try:
        if overwrite:
            descriptor, name = tempfile.mkstemp(
                prefix=f".{destination.name}.",
                dir=destination.parent,
            )
            temporary_path = Path(name)
            with os.fdopen(descriptor, "wb") as stream:
                count = client.configs.download_file(
                    config_id=config_id,
                    path=config_path,
                    destination=stream,
                )
            os.replace(temporary_path, destination)
            temporary_path = None
            return count

        with destination.open("xb") as stream:
            direct_destination_created = True
            count = client.configs.download_file(
                config_id=config_id,
                path=config_path,
                destination=stream,
            )
        direct_destination_created = False
        return count
    except OSError:
        if direct_destination_created:
            destination.unlink(missing_ok=True)
    except Exception:
        if direct_destination_created:
            destination.unlink(missing_ok=True)
        raise
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    raise ConfigurationError("Could not write the config file destination.")
