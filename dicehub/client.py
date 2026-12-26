from __future__ import annotations

from types import TracebackType
from typing import Literal

import httpx

from dicehub._core.defaults import DEFAULT_BASE_URL
from dicehub._core.graphql import GraphQLExecutor, GraphQLTransport
from dicehub._core.rest_v1 import ReadApi, RestReadExecutor, validate_read_options
from dicehub._rest_reads import REST_READS
from dicehub.api_keys.service import ApiKeysService
from dicehub.apps.service import AppsService
from dicehub.auth.models import IdentityMode
from dicehub.auth.service import AuthService
from dicehub.configs.service import ConfigsService
from dicehub.groups.service import GroupsService
from dicehub.projects.service import ProjectsService
from dicehub.resources.service import ResourcesService
from dicehub.runs.service import RunsService
from dicehub.storage.service import StorageService
from dicehub.studies.service import StudiesService
from dicehub.teams.service import TeamsService
from dicehub.templates.service import TemplatesService
from dicehub.users.service import UsersService


class Client:
    """Synchronous dicehub client."""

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
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        validate_read_options(read_api, api_protocol, project_reads)
        self._graphql = GraphQLTransport(
            base_url=base_url,
            api_key=api_key,
            session_cookie=session_cookie,
            timeout=timeout,
            transport=transport,
        )
        expected_identity_mode = (
            IdentityMode.API_KEY if api_key is not None else IdentityMode.SESSION
        )
        executor: GraphQLExecutor = self._graphql
        if read_api == "rest_v1":
            executor = RestReadExecutor(self._graphql, REST_READS)
        self.auth = AuthService(executor, expected_identity_mode=expected_identity_mode)
        self.api_keys = ApiKeysService(executor, identity_mode=expected_identity_mode)
        self.apps = AppsService(executor)
        self.configs = ConfigsService(executor, identity_mode=expected_identity_mode)
        self.groups = GroupsService(executor, identity_mode=expected_identity_mode)
        self.projects = ProjectsService(executor, identity_mode=expected_identity_mode)
        self.resources = ResourcesService(executor)
        self.runs = RunsService(executor, identity_mode=expected_identity_mode)
        self.storage = StorageService(executor)
        self.studies = StudiesService(executor)
        self.teams = TeamsService(executor)
        self.templates = TemplatesService(executor)
        self.users = UsersService(executor)

    def close(self) -> None:
        self._graphql.close()

    def __enter__(self) -> Client:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
