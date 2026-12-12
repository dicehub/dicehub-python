"""Fixed operations and common checks for saved log reads."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from dicehub._core.status import ResponseStatus, raise_for_status
from dicehub._core.validation import (
    MAX_CURSOR_LENGTH,
    MAX_SAFE_FLOAT_INTEGER,
    is_valid_id,
    validated_search_filter,
)
from dicehub.auth.models import IdentityMode
from dicehub.errors import ConfigurationError, ProtocolError
from dicehub.projects.models import SortOrder
from dicehub.resources._validation import validated_data_path
from dicehub.resources.models import Resource, ResourceType
from dicehub.runs._graphql import ListInfoPayload
from dicehub.runs._responses import _validated_response
from dicehub.runs._validation import (
    validated_enum,
    validated_offset,
    validated_page_size,
    validated_uuid,
)
from dicehub.runs.models import RunLogContent, RunLogEntry, RunLogPage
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

GET_LOG_QUERY = """
query GetRunLog($runId: String!) {
  runs {
    getSingleRunById(runId: $runId) {
      status { succeeded error }
      run { runId namespaceId }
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


class _Run(_WireModel):
    run_id: str = Field(alias="runId")
    namespace_id: str = Field(alias="namespaceId")


class _SingleRun(_WireModel):
    status: ResponseStatus
    run: _Run | None


class _GetRuns(_WireModel):
    single: _SingleRun = Field(alias="getSingleRunById")


class _GetData(_WireModel):
    runs: _GetRuns


def checked_run_id(run_id: str, mode: IdentityMode | None, *, rest: bool) -> str:
    if mode is not IdentityMode.SESSION:
        raise ConfigurationError("Saved run logs require session-cookie authentication.")
    if rest:
        raise ConfigurationError("Saved run logs require the GraphQL protocol.")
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


def _storage_path(run_id: str, path: str) -> str:
    if not isinstance(path, str) or "%" in path:
        raise ConfigurationError("Run log path is invalid.")
    return validated_data_path(f"run/{run_id}/result/logs/{path}")


def _log_entry(run_id: str, key: str) -> RunLogEntry:
    prefix = f"data/run/{run_id}/result/logs/"
    if not key.startswith(prefix):
        raise ProtocolError("dicehub returned a log outside the requested run.")
    path = key[len(prefix) :]
    try:
        _storage_path(run_id, path)
    except ConfigurationError:
        pass
    else:
        return RunLogEntry(run_id=run_id, path=path)
    raise ProtocolError("dicehub returned an invalid run log path.")


def log_page(data: dict[str, object], run_id: str, limit: int, offset: int) -> RunLogPage:
    payload = _validated_response(_ListData, data).runs.listing
    raise_for_status(payload.status)
    info, keys = payload.info, payload.logs
    if (
        info is None
        or keys is None
        or info.offset != offset
        or len(keys) > limit
        or (keys and info.count < offset + len(keys))
        or info.count > MAX_SAFE_FLOAT_INTEGER
        or not _valid_cursor(info.cursor)
        or len(set(keys)) != len(keys)
    ):
        raise ProtocolError("dicehub returned an invalid run log page.")
    entries = tuple(_log_entry(run_id, key) for key in keys)
    return RunLogPage(logs=entries, offset=offset, count=int(info.count), cursor=info.cursor)


def checked_storage_path(run_id: str, path: str, max_bytes: int) -> str:
    if (
        isinstance(max_bytes, bool)
        or not isinstance(max_bytes, int)
        or not 1 <= max_bytes <= MAX_LOG_BYTES
    ):
        raise ConfigurationError("Run log limit must be between 1 byte and 2 MiB.")
    return _storage_path(run_id, path)


def log_namespace(data: dict[str, object], run_id: str) -> str:
    payload = _validated_response(_GetData, data).runs.single
    raise_for_status(payload.status)
    run = payload.run
    if run is None or run.run_id != run_id or not is_valid_id(run.namespace_id):
        raise ProtocolError("dicehub returned an invalid run for the requested log.")
    return run.namespace_id


def log_endpoint(resource: Resource, namespace_id: str, storage_path: str) -> str:
    if (
        resource.namespace_id != namespace_id
        or resource.key != f"data/{storage_path}"
        or resource.resource_type is not ResourceType.FILE
    ):
        raise ProtocolError("dicehub returned an unexpected run log resource.")
    return _storage_endpoint(namespace_id, storage_path)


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
