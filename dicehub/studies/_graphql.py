from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from dicehub._core.status import ResponseStatus
from dicehub.runs._graphql import _parsed_timestamp
from dicehub.runs._validation import validated_uuid
from dicehub.runs.models import RunState
from dicehub.studies.models import Study, StudyRun, StudyState

_FIELDS = """
    studyId appId configId bootstrapRunId state stopRequested createdAt updatedAt
    runs { runId state flow stage }
"""
GET = (
    """
query GetStudy($configId: String!, $studyId: String!) {
  studies { getStudy(configId: $configId, studyId: $studyId) {
    status { succeeded error } study { """
    + _FIELDS
    + """ }
  } }
}"""
)
LIST = (
    """
query ListStudies($configId: String!, $limit: Int!, $offset: Int!) {
  studies { listStudies(configId: $configId, limit: $limit, offset: $offset) {
    status { succeeded error } hasMore studies { """
    + _FIELDS
    + """ }
  } }
}"""
)
START = (
    """
mutation StartStudy($configId: String!, $stages: [String!]!, $machineTypeId: String!,
    $nodeCount: Int!, $cpuCount: Int, $configuration: String!,
    $windDirections: [Int!], $sourceStudyId: String) {
  studies { startStudy(configId: $configId, stages: $stages, machineTypeId: $machineTypeId,
    nodeCount: $nodeCount, cpuCount: $cpuCount, configuration: $configuration,
    windDirections: $windDirections, sourceStudyId: $sourceStudyId, notify: false) {
    status { succeeded error } study { """
    + _FIELDS
    + """ }
  } }
}"""
)
STOP = """
mutation StopStudy($configId: String!, $studyId: String!) {
  studies { stopStudy(configId: $configId, studyId: $studyId) { status { succeeded error } } }
}"""


class _Wire(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class _Run(_Wire):
    run_id: str = Field(alias="runId")
    state: str
    flow: str | None = Field(max_length=256)
    stage: int | None = Field(ge=0)


class _Study(_Wire):
    study_id: str = Field(alias="studyId")
    config_id: str = Field(alias="configId", pattern=r"^[1-9][0-9]{0,255}$")
    app_id: str = Field(alias="appId", pattern=r"^[1-9][0-9]{0,255}$")
    bootstrap_run_id: str = Field(alias="bootstrapRunId")
    state: StudyState
    stop_requested: bool = Field(alias="stopRequested")
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")
    runs: list[_Run] = Field(max_length=128)

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def timestamp(cls, value: object) -> datetime:
        return _parsed_timestamp(value)

    def convert(self, config_id: str, study_id: str | None = None) -> Study:
        identifier = validated_uuid(self.study_id, "study ID")
        if self.config_id != config_id or (study_id is not None and identifier != study_id):
            raise ValueError
        runs = tuple(
            StudyRun(
                run_id=validated_uuid(r.run_id, "run ID"),
                state=RunState(r.state),
                flow=r.flow,
                stage=r.stage,
            )
            for r in self.runs
        )
        if len({r.run_id for r in runs}) != len(runs) or any(
            r.flow is not None and not r.flow.isprintable() for r in runs
        ):
            raise ValueError
        return Study(
            study_id=identifier,
            config_id=config_id,
            app_id=self.app_id,
            bootstrap_run_id=validated_uuid(self.bootstrap_run_id, "bootstrap run ID"),
            state=self.state,
            stop_requested=self.stop_requested,
            created_at=self.created_at,
            updated_at=self.updated_at,
            runs=runs,
        )


class _Ack(_Wire):
    status: ResponseStatus


class _Detail(_Ack):
    study: _Study | None


class _List(_Ack):
    studies: list[_Study] | None = Field(max_length=50)
    has_more: bool = Field(alias="hasMore")


class _Get(_Wire):
    result: _Detail = Field(alias="getStudy")


class _Start(_Wire):
    result: _Detail = Field(alias="startStudy")


class _Stop(_Wire):
    result: _Ack = Field(alias="stopStudy")


class _Listing(_Wire):
    result: _List = Field(alias="listStudies")


class GetData(_Wire):
    studies: _Get


class StartData(_Wire):
    studies: _Start


class StopData(_Wire):
    studies: _Stop


class ListData(_Wire):
    studies: _Listing
