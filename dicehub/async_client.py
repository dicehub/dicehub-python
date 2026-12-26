from __future__ import annotations

from types import TracebackType
from typing import Literal

import httpx

from dicehub._core.async_graphql import AsyncGraphQLExecutor, AsyncGraphQLTransport
from dicehub._core.defaults import DEFAULT_BASE_URL
from dicehub._core.rest_v1 import AsyncRestReadExecutor, ReadApi, validate_read_options
from dicehub._rest_reads import REST_READS
from dicehub.api_keys.async_service import AsyncApiKeysService
from dicehub.apps.async_service import AsyncAppsService
from dicehub.auth.async_service import AsyncAuthService
from dicehub.auth.models import IdentityMode
from dicehub.configs.async_service import AsyncConfigsService
from dicehub.groups.async_service import AsyncGroupsService
from dicehub.projects.async_service import AsyncProjectsService
from dicehub.resources.async_service import AsyncResourcesService
from dicehub.runs.async_service import AsyncRunsService
from dicehub.storage.async_service import AsyncStorageService
from dicehub.studies.async_service import AsyncStudiesService
from dicehub.teams.async_service import AsyncTeamsService
from dicehub.templates.async_service import AsyncTemplatesService
from dicehub.users.async_service import AsyncUsersService


class AsyncClient:
    """Asynchronous dicehub client."""

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        api_key: str | None = None,
        session_cookie: str | None = None,
        read_api: ReadApi = "graphql",
        api_protocol: Literal["graphql"] = "graphql",
        project_reads: Literal["graphql"] = "graphql",
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        validate_read_options(read_api, api_protocol, project_reads)
        self._graphql = AsyncGraphQLTransport(
            base_url=base_url,
            api_key=api_key,
            session_cookie=session_cookie,
            timeout=timeout,
            transport=transport,
        )
        expected_identity_mode = (
            IdentityMode.API_KEY if api_key is not None else IdentityMode.SESSION
        )
        executor: AsyncGraphQLExecutor = self._graphql
        if read_api == "rest_v1":
            executor = AsyncRestReadExecutor(self._graphql, REST_READS)
        self.auth = AsyncAuthService(executor, expected_identity_mode=expected_identity_mode)
        self.api_keys = AsyncApiKeysService(executor, identity_mode=expected_identity_mode)
        self.apps = AsyncAppsService(executor)
        self.configs = AsyncConfigsService(executor, identity_mode=expected_identity_mode)
        self.groups = AsyncGroupsService(executor, identity_mode=expected_identity_mode)
        self.projects = AsyncProjectsService(executor, identity_mode=expected_identity_mode)
        self.resources = AsyncResourcesService(executor)
        self.runs = AsyncRunsService(executor, identity_mode=expected_identity_mode)
        self.storage = AsyncStorageService(executor)
        self.studies = AsyncStudiesService(executor)
        self.teams = AsyncTeamsService(executor)
        self.templates = AsyncTemplatesService(executor)
        self.users = AsyncUsersService(executor)

    async def aclose(self) -> None:
        await self._graphql.aclose()

    async def __aenter__(self) -> AsyncClient:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()
