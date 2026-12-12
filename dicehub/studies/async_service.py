from __future__ import annotations

from asyncio import sleep
from collections.abc import Sequence
from time import monotonic

import dicehub.studies._contract as contract
import dicehub.studies._graphql as wire
from dicehub._core.async_graphql import AsyncGraphQLExecutor
from dicehub.errors import ConfigurationError
from dicehub.runs._validation import validated_wait_settings
from dicehub.studies.models import Study, StudyPage


class AsyncStudiesService:
    def __init__(self, graphql: AsyncGraphQLExecutor, *, enabled: bool = True) -> None:
        self._graphql = graphql
        self._enabled = enabled

    def _check(self) -> None:
        if not self._enabled:
            raise ConfigurationError("Studies require the GraphQL protocol.")

    async def list(self, *, config_id: str, limit: int = 20, offset: int = 0) -> StudyPage:
        self._check()
        result = await self._graphql.execute(
            operation_name="ListStudies",
            query=wire.LIST,
            variables=contract.listing(config_id, limit, offset),
            max_response_bytes=4 * 1024 * 1024,
        )
        return contract.page(result.data, config_id, limit, offset)

    async def get(self, *, config_id: str, study_id: str) -> Study:
        return await self._get(config_id, study_id, None)

    async def _get(self, config_id: str, study_id: str, remaining: float | None) -> Study:
        self._check()
        result = await self._graphql.execute(
            operation_name="GetStudy",
            query=wire.GET,
            variables=contract.target(config_id, study_id),
            timeout_cap=remaining,
            max_response_bytes=256 * 1024,
        )
        return contract.detail(result.data, config_id, study_id)

    async def status(self, *, config_id: str, study_id: str) -> Study:
        return await self.get(config_id=config_id, study_id=study_id)

    async def wait(
        self, *, config_id: str, study_id: str, timeout: float, interval: float = 2
    ) -> Study:
        timeout, interval = validated_wait_settings(timeout, interval)
        if timeout > 86400 or not 1 <= interval <= 60:
            raise ConfigurationError(
                "Study waits allow 1 to 86400 seconds and intervals of 1 to 60 seconds."
            )
        deadline = monotonic() + timeout
        while (remaining := deadline - monotonic()) > 0:
            study = await self._get(config_id, study_id, remaining)
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            if contract.terminal(study):
                return study
            await sleep(min(interval, remaining))
        raise contract.StudyTimeoutError("The study did not finish before the timeout.")

    async def start(
        self,
        *,
        config_id: str,
        stages: Sequence[str],
        machine_type_id: str,
        node_count: int = 1,
        cpu_count: int | None = None,
        configuration: str = "1",
        wind_directions: Sequence[int] = (),
        source_study_id: str | None = None,
    ) -> Study:
        self._check()
        variables = contract.start_variables(
            config_id,
            stages,
            machine_type_id,
            node_count,
            cpu_count,
            configuration,
            wind_directions,
            source_study_id,
        )
        try:
            result = await self._graphql.execute(
                operation_name="StartStudy",
                query=wire.START,
                variables=variables,
                max_response_bytes=256 * 1024,
            )
            return contract.detail(result.data, config_id)
        except contract.AMBIGUOUS as error:
            mapped = contract.unknown(error)
        raise mapped

    async def stop(self, *, config_id: str, study_id: str) -> None:
        self._check()
        variables = contract.target(config_id, study_id)
        try:
            result = await self._graphql.execute(
                operation_name="StopStudy", query=wire.STOP, variables=variables
            )
            contract.stopped(result.data)
            return
        except contract.AMBIGUOUS as error:
            mapped = contract.unknown(error)
        raise mapped
