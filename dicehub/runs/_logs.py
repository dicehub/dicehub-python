"""Fixed operations and common checks for saved log reads."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from dicehub._core.status import ResponseStatus, raise_for_status
from dicehub._core.validation import (
    MAX_CURSOR_LENGTH,
    MAX_SAFE_FLOAT_INTEGER,
    validated_search_filter,
)
from dicehub.auth.models import IdentityMode
from dicehub.errors import ConfigurationError, ProtocolError
from dicehub.projects.models import SortOrder
from dicehub.resources._validation import validated_data_path
from dicehub.resources.models import Resource, ResourcePage, ResourceType
from dicehub.runs._graphql import ListInfoPayload
from dicehub.runs._responses import _validated_response
from dicehub.runs._validation import (
    validated_enum,
    validated_offset,
    validated_page_size,
    validated_uuid,
)
from dicehub.runs.models import RunLogContent, RunLogEntry, RunLogPage, RunResultFolder
from dicehub.storage.service import _storage_endpoint

MAX_LOG_BYTES = 2 * 1024 * 1024
MAX_LIST_BYTES = 1024 * 1024
LOG_MEDIA_TYPES = frozenset({"text/plain", "text/csv", "application/octet-stream"})

LIST_LOGS_QUERY = """
query ListRunLogs(
  $runId: String!, $searchFilter: String, $order: OrderTypeEnum!,
  $limit: Float!, $offset: Float!, $cursor: String
) {
  runs {
    listRunLogsById(runId: $runId, searchFilter: $searchFilter, order: $order,
      limit: $limit, offset: $offset, ahead: 1, cursor: $cursor) {
      status { succeeded error }
      info { offset count cursor }
      logs
    }
  }
}
"""


class _WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class _Listing(_WireModel):
    status: ResponseStatus
    info: ListInfoPayload | None
    logs: list[str] | None


class _ListRuns(_WireModel):
    listing: _Listing = Field(alias="listRunLogsById")


class _ListData(_WireModel):
    runs: _ListRuns


def checked_run_id(run_id: str, mode: IdentityMode | None) -> str:
    if mode is not IdentityMode.SESSION:
        raise ConfigurationError("Saved run logs require session-cookie authentication.")
    return validated_uuid(run_id, "run ID")


def _valid_cursor(cursor: str) -> bool:
    return (
        isinstance(cursor, str)
        and len(cursor) <= MAX_CURSOR_LENGTH
        and cursor.isascii()
        and cursor.isprintable()
    )


def list_variables(
    run_id: str,
    search_filter: str | None,
    order: SortOrder,
    limit: int,
    offset: int,
    cursor: str | None,
) -> dict[str, object]:
    if cursor is not None and not _valid_cursor(cursor):
        raise ConfigurationError("Run log cursor is invalid.")
    return {
        "runId": run_id,
        "searchFilter": validated_search_filter(search_filter, "Run log"),
        "order": validated_enum(order, SortOrder, "run log sort order").value,
        "limit": float(validated_page_size(limit)),
        "offset": float(validated_offset(offset)),
        "cursor": cursor,
    }


def run_folder(run_id: str) -> str:
    return f"run/{run_id}/result"


def storage_path(folder: str, path: str) -> str:
    if not isinstance(path, str) or "%" in path:
        raise ConfigurationError("Run log path is invalid.")
    return validated_data_path(f"{folder}/logs/{path}")


def _log_entry(run_id: str, folder: str, key: str) -> RunLogEntry:
    prefix = f"data/{folder}/logs/"
    if not key.startswith(prefix):
        raise ProtocolError("dicehub returned a log outside the requested run.")
    path = key[len(prefix) :]
    try:
        storage_path(folder, path)
    except ConfigurationError:
        pass
    else:
        return RunLogEntry(run_id=run_id, path=path)
    raise ProtocolError("dicehub returned an invalid run log path.")


def log_page(data: dict[str, object], run_id: str, limit: int, offset: int) -> RunLogPage:
    payload = _validated_response(_ListData, data).runs.listing
    raise_for_status(payload.status)
    info, keys = payload.info, payload.logs
    if info is None or keys is None or info.offset != offset:
        raise ProtocolError("dicehub returned an invalid run log page.")
    return _checked_page(run_id, run_folder(run_id), keys, limit, offset, info.count, info.cursor)


def study_log_page(
    page: ResourcePage, folder: RunResultFolder, limit: int, offset: int
) -> RunLogPage:
    if page.offset != offset or any(
        resource.namespace_id != folder.namespace_id
        or resource.resource_type is not ResourceType.FILE
        for resource in page.resources
    ):
        raise ProtocolError("dicehub returned an invalid run log page.")
    keys = [resource.key for resource in page.resources]
    return _checked_page(folder.run_id, folder.path, keys, limit, offset, page.count, page.cursor)


def _checked_page(
    run_id: str,
    folder: str,
    keys: list[str],
    limit: int,
    offset: int,
    count: float,
    cursor: str,
) -> RunLogPage:
    if (
        len(keys) > limit
        or (keys and count < offset + len(keys))
        or count > MAX_SAFE_FLOAT_INTEGER
        or not _valid_cursor(cursor)
        or len(set(keys)) != len(keys)
    ):
        raise ProtocolError("dicehub returned an invalid run log page.")
    entries = tuple(_log_entry(run_id, folder, key) for key in keys)
    return RunLogPage(logs=entries, offset=offset, count=int(count), cursor=cursor)


def check_get_input(run_id: str, path: str, max_bytes: int) -> None:
    if (
        isinstance(max_bytes, bool)
        or not isinstance(max_bytes, int)
        or not 1 <= max_bytes <= MAX_LOG_BYTES
    ):
        raise ConfigurationError("Run log limit must be between 1 byte and 2 MiB.")
    storage_path(run_folder(run_id), path)


def log_endpoint(resource: Resource, namespace_id: str, path: str) -> str:
    if (
        resource.namespace_id != namespace_id
        or resource.key != f"data/{path}"
        or resource.resource_type is not ResourceType.FILE
    ):
        raise ProtocolError("dicehub returned an unexpected run log resource.")
    return _storage_endpoint(namespace_id, path)


def log_content(run_id: str, namespace_id: str, path: str, body: bytes) -> RunLogContent:
    content: str | None = None
    try:
        content = body.decode("utf-8")
    except UnicodeDecodeError:
        pass
    if content is None:
        raise ProtocolError("dicehub returned a run log with invalid UTF-8.")
    return RunLogContent(
        run_id=run_id, namespace_id=namespace_id, path=path, bytes=len(body), content=content
    )
