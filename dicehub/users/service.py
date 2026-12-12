from __future__ import annotations

from pydantic import ValidationError

import dicehub.users._rest_calls as _rest_calls
from dicehub._core.graphql import GraphQLExecutor
from dicehub._core.rest_v2 import RestV2Executor
from dicehub._core.status import raise_for_status
from dicehub.errors import ProtocolError, SelectorResolutionError
from dicehub.users._graphql import (
    SEARCH_MEMBERSHIP_CANDIDATES_QUERY,
    WHO_AM_I_QUERY,
    SearchMembershipCandidatesData,
    WhoAmIData,
)
from dicehub.users._validation import (
    validated_namespace_id,
    validated_search_filter,
    validated_username,
)
from dicehub.users.models import MembershipCandidate, User


class UsersService:
    def __init__(self, graphql: GraphQLExecutor, *, rest_api: RestV2Executor | None = None) -> None:
        self._graphql = graphql
        self._rest_api = rest_api

    def me(self) -> User:
        if self._rest_api is not None:
            return _rest_calls.me(self._rest_api)
        result = self._graphql.execute(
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

    def search_membership_candidates(
        self,
        *,
        namespace_id: str,
        search_filter: str,
    ) -> tuple[MembershipCandidate, ...]:
        """Find up to ten users eligible for membership in this namespace."""
        valid_namespace_id = validated_namespace_id(namespace_id)
        valid_filter = validated_search_filter(search_filter)
        if self._rest_api is not None:
            return _rest_calls.search_membership_candidates(
                self._rest_api, valid_namespace_id, valid_filter
            )
        result = self._graphql.execute(
            operation_name="SearchMembershipCandidates",
            query=SEARCH_MEMBERSHIP_CANDIDATES_QUERY,
            variables={
                "namespaceId": valid_namespace_id,
                "searchFilter": valid_filter,
            },
        )
        return _candidates_from_response(result.data)

    def resolve_membership_candidate(
        self,
        *,
        namespace_id: str,
        username: str,
    ) -> MembershipCandidate:
        valid_username = validated_username(username)
        candidates = self.search_membership_candidates(
            namespace_id=namespace_id, search_filter=valid_username
        )
        return _exact_candidate(candidates, valid_username)


def _candidates_from_response(data: dict[str, object]) -> tuple[MembershipCandidate, ...]:
    response: SearchMembershipCandidatesData | None = None
    try:
        response = SearchMembershipCandidatesData.model_validate(data)
    except ValidationError:
        pass
    if response is None:
        raise ProtocolError("dicehub returned an incompatible membership candidate response.")
    payload = response.users.search_membership_candidates
    raise_for_status(payload.status)
    if payload.candidates is None:
        raise ProtocolError("dicehub returned a successful response without membership candidates.")
    return tuple(
        MembershipCandidate(user_id=item.user_id, username=item.username)
        for item in payload.candidates
    )


def _exact_candidate(
    candidates: tuple[MembershipCandidate, ...], username: str
) -> MembershipCandidate:
    matches = tuple(item for item in candidates if item.username.casefold() == username.casefold())
    if len(matches) != 1:
        raise SelectorResolutionError(
            selector="username", reason="NOT_FOUND" if not matches else "AMBIGUOUS"
        )
    return matches[0]
