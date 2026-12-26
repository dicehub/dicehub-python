"""Find the storage folder that holds the result files of one run."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from dicehub._core.async_graphql import AsyncGraphQLExecutor
from dicehub._core.graphql import GraphQLExecutor
from dicehub._core.status import ResponseStatus, raise_for_status
from dicehub._core.validation import is_valid_id
from dicehub.errors import APIError, ConfigurationError, ProtocolError
from dicehub.resources._validation import validated_data_path
from dicehub.runs._graphql import RunStateValue
from dicehub.runs._responses import _validated_response
from dicehub.runs._validation import validated_uuid
from dicehub.runs.models import RunResultFolder

GET_FOLDER_QUERY = """
query GetRunOutputFolder($runId: String!) {
  runs {
    getSingleRunById(runId: $runId) {
      status { succeeded error }
      run { runId namespaceId state studyId }
    }
  }
}
"""

# API keys that have only VIEW_RUN_INFO cannot read outputData. Request it for study runs only.
GET_OUTPUT_PATHS_QUERY = """
query GetRunOutputPaths($runId: String!) {
  runs {
    getSingleRunById(runId: $runId) {
      status { succeeded error }
      run { runId namespaceId studyId outputData }
    }
  }
}
"""

_TERMINAL_STATES = frozenset({"FINISHED", "STOPPED", "FAILED", "INTERRUPTED", "CANCELED"})
_CONFIG_PREFIX = "data/config/"
_STUDY_OUTPUT = re.compile(
    r"data/(config/([0-9]+)/studies/([0-9a-f-]{36})/results/[A-Za-z0-9_-]+(?:\.[0-9]+)?)"
)


class RunAccessDeniedError(APIError):
    """The credential cannot read the run. Callers see the public API_ERROR code."""


class _WireModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class _Run(_WireModel):
    run_id: str = Field(alias="runId")
    namespace_id: str = Field(alias="namespaceId")
    study_id: str | None = Field(alias="studyId")


class _StateRun(_Run):
    state: RunStateValue


class _OutputRun(_Run):
    output_data: list[str] | None = Field(alias="outputData")


class _StateSingle(_WireModel):
    status: ResponseStatus
    run: _StateRun | None


class _OutputSingle(_WireModel):
    status: ResponseStatus
    run: _OutputRun | None


class _StateRuns(_WireModel):
    single: _StateSingle = Field(alias="getSingleRunById")


class _OutputRuns(_WireModel):
    single: _OutputSingle = Field(alias="getSingleRunById")


class _StateData(_WireModel):
    runs: _StateRuns


class _OutputData(_WireModel):
    runs: _OutputRuns


def _check_status(status: ResponseStatus, denied: str) -> None:
    if not status.succeeded and status.error == "PERMISSIONS_ERROR":
        raise RunAccessDeniedError(denied)
    raise_for_status(status)


def _check_run(run: _Run | None, run_id: str) -> None:
    if run is None or run.run_id != run_id or not is_valid_id(run.namespace_id):
        raise ProtocolError("dicehub returned an invalid run for the requested result folder.")


def _run_folder(run: _Run) -> RunResultFolder:
    return RunResultFolder(
        run_id=run.run_id, namespace_id=run.namespace_id, path=f"run/{run.run_id}/result"
    )


def folder_from_run(data: dict[str, object], run_id: str) -> RunResultFolder | None:
    """Return the folder, or None when only the output paths of the run can tell it."""
    payload = _validated_response(_StateData, data).runs.single
    _check_status(payload.status, "The credential cannot read this run.")
    run = payload.run
    _check_run(run, run_id)
    assert run is not None
    # dicehub copies the files of a study stage to the study folder when the run ends.
    if run.study_id is None or run.state not in _TERMINAL_STATES:
        return _run_folder(run)
    return None


def folder_from_outputs(data: dict[str, object], run_id: str) -> RunResultFolder:
    payload = _validated_response(_OutputData, data).runs.single
    _check_status(
        payload.status,
        "The credential cannot read the output location of this study run. It needs VIEW_RUN.",
    )
    run = payload.run
    _check_run(run, run_id)
    assert run is not None
    outputs = run.output_data or []
    if not any(output.startswith(_CONFIG_PREFIX) for output in outputs):
        return _run_folder(run)
    match = _STUDY_OUTPUT.fullmatch(outputs[0]) if len(outputs) == 1 else None
    if match is None or not is_valid_id(match[2]) or match[3] != run.study_id:
        raise ProtocolError("dicehub returned an invalid output location for a study run.")
    path: str | None = None
    try:
        path = validated_data_path(match[1])
    except ConfigurationError:
        pass
    if path is None:
        raise ProtocolError("dicehub returned an invalid output location for a study run.")
    return RunResultFolder(run_id=run.run_id, namespace_id=run.namespace_id, path=path)


class RunResultFolderReads:
    _graphql: GraphQLExecutor

    def get_result_folder(self, *, run_id: str) -> RunResultFolder:
        """Find the storage folder that holds the result files of one run."""
        run_id = validated_uuid(run_id, "run ID")
        variables: dict[str, object] = {"runId": run_id}
        result = self._graphql.execute(
            operation_name="GetRunOutputFolder", query=GET_FOLDER_QUERY, variables=variables
        )
        folder = folder_from_run(result.data, run_id)
        if folder is None:
            result = self._graphql.execute(
                operation_name="GetRunOutputPaths",
                query=GET_OUTPUT_PATHS_QUERY,
                variables=variables,
            )
            folder = folder_from_outputs(result.data, run_id)
        return folder


class AsyncRunResultFolderReads:
    _graphql: AsyncGraphQLExecutor

    async def get_result_folder(self, *, run_id: str) -> RunResultFolder:
        """Find the storage folder that holds the result files of one run."""
        run_id = validated_uuid(run_id, "run ID")
        variables: dict[str, object] = {"runId": run_id}
        result = await self._graphql.execute(
            operation_name="GetRunOutputFolder", query=GET_FOLDER_QUERY, variables=variables
        )
        folder = folder_from_run(result.data, run_id)
        if folder is None:
            result = await self._graphql.execute(
                operation_name="GetRunOutputPaths",
                query=GET_OUTPUT_PATHS_QUERY,
                variables=variables,
            )
            folder = folder_from_outputs(result.data, run_id)
        return folder
