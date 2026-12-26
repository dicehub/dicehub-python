"""Shared validation and response handling for fixed study operations."""

from __future__ import annotations

from collections.abc import Sequence

from dicehub._core.status import raise_for_status
from dicehub.errors import (
    ConfigurationError,
    DiceHubError,
    GraphQLError,
    HTTPError,
    MutationOutcomeUnknownError,
    ProtocolError,
    TransportError,
)
from dicehub.runs._validation import (
    validated_id,
    validated_machine_type_id,
    validated_offset,
    validated_optional_positive_count,
    validated_page_size,
    validated_positive_count,
    validated_uuid,
)
from dicehub.studies._graphql import GetData, ListData, StartData, StopData
from dicehub.studies.models import Study, StudyPage

_STAGES = {"meshing", "solving", "meshing-solving", "generate-planes", "post-processing"}


class StudyTimeoutError(DiceHubError):
    code = "STUDY_TIMEOUT"
    exit_code = 6
    default_retryable = True


class StudyFailedError(DiceHubError):
    code = "STUDY_FAILED"
    exit_code = 4

    def __init__(self, study: Study) -> None:
        super().__init__("The study failed.")
        self.study = study

    def as_dict(self) -> dict[str, object]:
        return {
            **super().as_dict(),
            "study_id": self.study.study_id,
            "config_id": self.study.config_id,
        }


def target(config_id: str, study_id: str) -> dict[str, object]:
    return {
        "configId": validated_id(config_id, "config ID"),
        "studyId": validated_uuid(study_id, "study ID"),
    }


def listing(config_id: str, limit: int, offset: int) -> dict[str, object]:
    return {
        "configId": validated_id(config_id, "config ID"),
        "limit": validated_page_size(limit),
        "offset": validated_offset(offset),
    }


def start_variables(
    config_id: str,
    stages: Sequence[str],
    machine_type_id: str,
    node_count: int,
    cpu_count: int | None,
    configuration: str,
    wind_directions: Sequence[int],
    source_study_id: str | None,
) -> dict[str, object]:
    if (
        not isinstance(stages, Sequence)
        or isinstance(stages, (str, bytes))
        or not 1 <= len(stages) <= 4
        or any(not isinstance(s, str) or s not in _STAGES for s in stages)
        or len(set(stages)) != len(stages)
    ):
        raise ConfigurationError("Select one to four distinct study stages.")
    if configuration not in ("1", "2"):
        raise ConfigurationError("Study configuration must be 1 or 2.")
    if (
        not isinstance(wind_directions, Sequence)
        or isinstance(wind_directions, (str, bytes))
        or len(wind_directions) > 72
        or any(type(d) is not int or not 0 <= d < 360 for d in wind_directions)
        or len(set(wind_directions)) != len(wind_directions)
    ):
        raise ConfigurationError("Use up to 72 distinct whole wind directions from 0 to 359.")
    return {
        "configId": validated_id(config_id, "config ID"),
        "stages": list(stages),
        "machineTypeId": validated_machine_type_id(machine_type_id),
        "nodeCount": validated_positive_count(node_count, "node count"),
        "cpuCount": validated_optional_positive_count(cpu_count, "CPU count"),
        "configuration": configuration,
        "windDirections": list(wind_directions),
        "sourceStudyId": validated_uuid(source_study_id, "source study ID")
        if source_study_id is not None
        else None,
    }


AMBIGUOUS = (GraphQLError, HTTPError, ProtocolError, TransportError)


def unknown_start(error: DiceHubError) -> MutationOutcomeUnknownError:
    return MutationOutcomeUnknownError(
        "The study may have started. List the studies of this configuration before you retry.",
        request_id=error.request_id,
    )


def unknown_stop(error: DiceHubError) -> MutationOutcomeUnknownError:
    return MutationOutcomeUnknownError(
        "The study may have received the stop request. Check its status before you retry.",
        request_id=error.request_id,
    )


def _invalid() -> ProtocolError:
    return ProtocolError("dicehub returned an incompatible study response.")


def detail(data: dict[str, object], config_id: str, study_id: str | None = None) -> Study:
    try:
        payload = (
            StartData.model_validate(data).studies.result
            if study_id is None
            else GetData.model_validate(data).studies.result
        )
        raise_for_status(payload.status)
        if payload.study is not None:
            return payload.study.convert(config_id, study_id.lower() if study_id else None)
    except (ValueError, ConfigurationError, OverflowError):
        pass
    raise _invalid()


def page(data: dict[str, object], config_id: str, limit: int, offset: int) -> StudyPage:
    try:
        result = ListData.model_validate(data).studies.result
        raise_for_status(result.status)
        if (
            result.studies is None
            or len(result.studies) > limit
            or (result.has_more and not result.studies)
        ):
            raise ValueError
        studies = tuple(item.convert(config_id) for item in result.studies)
        if len({s.study_id for s in studies}) != len(studies):
            raise ValueError
        return StudyPage(studies=studies, limit=limit, offset=offset, has_more=result.has_more)
    except (ValueError, ConfigurationError, OverflowError):
        pass
    raise _invalid()


def stopped(data: dict[str, object]) -> None:
    try:
        raise_for_status(StopData.model_validate(data).studies.result.status)
        return
    except ValueError:
        pass
    raise _invalid()


def terminal(study: Study) -> bool:
    if study.state == "FAILED":
        raise StudyFailedError(study)
    return study.state in ("FINISHED", "STOPPED")
