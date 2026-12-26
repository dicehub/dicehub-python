from __future__ import annotations

from io import BytesIO

import dicehub.runs._logs as _logs
from dicehub._core.async_graphql import AsyncGraphQLExecutor
from dicehub._core.graphql import GraphQLExecutor
from dicehub.auth.models import IdentityMode
from dicehub.projects.models import SortOrder
from dicehub.resources.async_service import AsyncResourcesService
from dicehub.resources.models import ResourceType
from dicehub.resources.service import ResourcesService
from dicehub.runs._result_folder import (
    AsyncRunResultFolderReads,
    RunAccessDeniedError,
    RunResultFolderReads,
)
from dicehub.runs.models import RunLogContent, RunLogPage


class RunLogReads(RunResultFolderReads):
    _graphql: GraphQLExecutor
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
        run_id = _logs.checked_run_id(run_id, self._identity_mode)
        variables = _logs.list_variables(run_id, search_filter, order, limit, offset, cursor)
        try:
            folder = self.get_result_folder(run_id=run_id)
        except RunAccessDeniedError:
            # The log list needs VIEW_APP only. Without VIEW_RUN, use it for all runs.
            folder = None
        if folder is not None and folder.path != _logs.run_folder(run_id):
            page = ResourcesService(self._graphql).list(
                namespace_id=folder.namespace_id,
                path=f"{folder.path}/logs",
                resource_type=ResourceType.FILE,
                search_filter=search_filter,
                recursive=True,
                order=order,
                limit=limit,
                offset=offset,
                cursor=cursor,
            )
            return _logs.study_log_page(page, folder, limit, offset)
        result = self._graphql.execute(
            operation_name="ListRunLogs",
            query=_logs.LIST_LOGS_QUERY,
            variables=variables,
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
        run_id = _logs.checked_run_id(run_id, self._identity_mode)
        _logs.check_get_input(run_id, path, max_bytes)
        folder = self.get_result_folder(run_id=run_id)
        namespace = folder.namespace_id
        storage_path = _logs.storage_path(folder.path, path)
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


class AsyncRunLogReads(AsyncRunResultFolderReads):
    _graphql: AsyncGraphQLExecutor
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
        run_id = _logs.checked_run_id(run_id, self._identity_mode)
        variables = _logs.list_variables(run_id, search_filter, order, limit, offset, cursor)
        try:
            folder = await self.get_result_folder(run_id=run_id)
        except RunAccessDeniedError:
            # The log list needs VIEW_APP only. Without VIEW_RUN, use it for all runs.
            folder = None
        if folder is not None and folder.path != _logs.run_folder(run_id):
            page = await AsyncResourcesService(self._graphql).list(
                namespace_id=folder.namespace_id,
                path=f"{folder.path}/logs",
                resource_type=ResourceType.FILE,
                search_filter=search_filter,
                recursive=True,
                order=order,
                limit=limit,
                offset=offset,
                cursor=cursor,
            )
            return _logs.study_log_page(page, folder, limit, offset)
        result = await self._graphql.execute(
            operation_name="ListRunLogs",
            query=_logs.LIST_LOGS_QUERY,
            variables=variables,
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
        run_id = _logs.checked_run_id(run_id, self._identity_mode)
        _logs.check_get_input(run_id, path, max_bytes)
        folder = await self.get_result_folder(run_id=run_id)
        namespace = folder.namespace_id
        storage_path = _logs.storage_path(folder.path, path)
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
