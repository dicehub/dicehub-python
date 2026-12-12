from __future__ import annotations

from io import BytesIO

import dicehub.runs._logs as _logs
from dicehub._core.async_graphql import AsyncGraphQLExecutor
from dicehub._core.graphql import GraphQLExecutor
from dicehub._core.rest_v2 import AsyncRestV2Executor, RestV2Executor
from dicehub.auth.models import IdentityMode
from dicehub.projects.models import SortOrder
from dicehub.resources.async_service import AsyncResourcesService
from dicehub.resources.service import ResourcesService
from dicehub.runs.models import RunLogContent, RunLogPage


class RunLogReads:
    _graphql: GraphQLExecutor
    _rest_api: RestV2Executor | None
    _identity_mode: IdentityMode | None

    def list_logs(
        self,
        *,
        run_id: str,
        search_filter: str | None = None,
        order: SortOrder = SortOrder.ASC,
        limit: int = 20,
        offset: int = 0,
        cursor: str | None = None,
    ) -> RunLogPage:
        """List one page of saved log paths using a session."""
        run_id = _logs.checked_run_id(run_id, self._identity_mode, rest=self._rest_api is not None)
        result = self._graphql.execute(
            operation_name="ListRunLogs",
            query=_logs.LIST_LOGS_QUERY,
            variables=_logs.list_variables(run_id, search_filter, order, limit, offset, cursor),
            max_response_bytes=_logs.MAX_LIST_BYTES,
        )
        return _logs.log_page(result.data, run_id, limit, offset)

    def get_log(
        self,
        *,
        run_id: str,
        path: str,
        max_bytes: int = _logs.MAX_LOG_BYTES,
    ) -> RunLogContent:
        """Read one complete saved UTF-8 log using a session."""
        run_id = _logs.checked_run_id(run_id, self._identity_mode, rest=self._rest_api is not None)
        storage_path = _logs.checked_storage_path(run_id, path, max_bytes)
        result = self._graphql.execute(
            operation_name="GetRunLog", query=_logs.GET_LOG_QUERY, variables={"runId": run_id}
        )
        namespace = _logs.log_namespace(result.data, run_id)
        resource = ResourcesService(self._graphql).get_by_key(
            namespace_id=namespace, path=storage_path
        )
        body = BytesIO()
        self._graphql.download_binary(
            path=_logs.log_endpoint(resource, namespace, storage_path),
            destination=body,
            max_bytes=max_bytes,
            content_label="run log",
            expected_media_type=_logs.LOG_MEDIA_TYPES,
            require_complete=True,
        )
        return _logs.log_content(run_id, namespace, path, body.getvalue())


class AsyncRunLogReads:
    _graphql: AsyncGraphQLExecutor
    _rest_api: AsyncRestV2Executor | None
    _identity_mode: IdentityMode | None

    async def list_logs(
        self,
        *,
        run_id: str,
        search_filter: str | None = None,
        order: SortOrder = SortOrder.ASC,
        limit: int = 20,
        offset: int = 0,
        cursor: str | None = None,
    ) -> RunLogPage:
        """List one page of saved log paths using a session."""
        run_id = _logs.checked_run_id(run_id, self._identity_mode, rest=self._rest_api is not None)
        result = await self._graphql.execute(
            operation_name="ListRunLogs",
            query=_logs.LIST_LOGS_QUERY,
            variables=_logs.list_variables(run_id, search_filter, order, limit, offset, cursor),
            max_response_bytes=_logs.MAX_LIST_BYTES,
        )
        return _logs.log_page(result.data, run_id, limit, offset)

    async def get_log(
        self,
        *,
        run_id: str,
        path: str,
        max_bytes: int = _logs.MAX_LOG_BYTES,
    ) -> RunLogContent:
        """Read one complete saved UTF-8 log using a session."""
        run_id = _logs.checked_run_id(run_id, self._identity_mode, rest=self._rest_api is not None)
        storage_path = _logs.checked_storage_path(run_id, path, max_bytes)
        result = await self._graphql.execute(
            operation_name="GetRunLog", query=_logs.GET_LOG_QUERY, variables={"runId": run_id}
        )
        namespace = _logs.log_namespace(result.data, run_id)
        resource = await AsyncResourcesService(self._graphql).get_by_key(
            namespace_id=namespace, path=storage_path
        )
        body = BytesIO()
        await self._graphql.download_binary(
            path=_logs.log_endpoint(resource, namespace, storage_path),
            destination=body,
            max_bytes=max_bytes,
            content_label="run log",
            expected_media_type=_logs.LOG_MEDIA_TYPES,
            require_complete=True,
        )
        return _logs.log_content(run_id, namespace, path, body.getvalue())
