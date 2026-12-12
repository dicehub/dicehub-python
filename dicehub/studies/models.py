from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from dicehub.runs.models import RunState

StudyState = Literal["PREPARING", "RUNNING", "FINISHED", "FAILED", "STOPPING", "STOPPED"]


class StudyRun(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    run_id: str
    state: RunState
    flow: str | None = Field(max_length=256)
    stage: int | None = Field(ge=0)


class Study(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    study_id: str
    config_id: str
    app_id: str
    bootstrap_run_id: str
    state: StudyState
    stop_requested: bool
    created_at: datetime
    updated_at: datetime
    runs: tuple[StudyRun, ...] = Field(max_length=128)


class StudyPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    studies: tuple[Study, ...]
    limit: int
    offset: int
    has_more: bool
