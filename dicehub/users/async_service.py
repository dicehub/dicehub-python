from __future__ import annotations

from pydantic import ValidationError

import dicehub.users._rest_async_calls as _rest_calls
from dicehub._core.async_graphql import AsyncGraphQLExecutor
from dicehub._core.rest_v2 import AsyncRestV2Executor
from dicehub._core.status import raise_for_status
from dicehub.errors import ProtocolError
from dicehub.users._graphql import (
    SEARCH_MEMBERSHIP_CANDIDATES_QUERY,
    WHO_AM_I_QUERY,
    WhoAmIData,
)
from dicehub.users._validation import (
    validated_namespace_id,
    validated_search_filter,
    validated_username,
)
from dicehub.users.models import MembershipCandidate, User
from dicehub.users.service import _candidates_from_response, _exact_candidate


class AsyncUsersService:
    def __init__(
        self, graphql: AsyncGraphQLExecutor, *, rest_api: AsyncRestV2Executor | None = None
    ) -> None:
        self._graphql = graphql
        self._rest_api = rest_api

    async def me(self) -> User:
        if self._rest_api is not None:
            return await _rest_calls.me(self._rest_api)
        result = await self._graphql.execute(
            operation_name="WhoAmI",
            query=WHO_AM_I_QUERY,
        )
        response: WhoAmIData | None = None
        try:
            response = WhoAmIData.model_validate(result.data)
        except ValidationError:
            pass
        if response is None:
            raise ProtocolError("dicehub returned an incompatible whoami response.")

        raise_for_status(response.users.me.status)
        if response.users.me.user is None:
            raise ProtocolError("dicehub returned a successful response without a user.")
        return User(
            user_id=response.users.me.user.user_id,
            username=response.users.me.user.username,
        )

    async def search_membership_candidates(
        self,
        *,
        namespace_id: str,
        search_filter: str,
    ) -> tuple[MembershipCandidate, ...]:
        """Find up to ten users eligible for membership in this namespace."""
        valid_namespace_id = validated_namespace_id(namespace_id)
        valid_filter = validated_search_filter(search_filter)
        if self._rest_api is not None:
            return await _rest_calls.search_membership_candidates(
                self._rest_api, valid_namespace_id, valid_filter
            )
        result = await self._graphql.execute(
            operation_name="SearchMembershipCandidates",
            query=SEARCH_MEMBERSHIP_CANDIDATES_QUERY,
            variables={
                "namespaceId": valid_namespace_id,
                "searchFilter": valid_filter,
            },
        )
        return _candidates_from_response(result.data)

    async def resolve_membership_candidate(
        self,
        *,
        namespace_id: str,
        username: str,
    ) -> MembershipCandidate:
        valid_username = validated_username(username)
        candidates = await self.search_membership_candidates(
            namespace_id=namespace_id, search_filter=valid_username
        )
        return _exact_candidate(candidates, valid_username)
