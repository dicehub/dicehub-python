"""Fixed profile and membership-candidate reads."""

from __future__ import annotations

import dicehub.users._rest_models as wire_models
from dicehub._core.rest_models import convert, identifier
from dicehub._core.rest_request import async_request as request
from dicehub._core.rest_v2 import AsyncRestV2Executor
from dicehub.users.models import MembershipCandidate, User


async def me(rest: AsyncRestV2Executor) -> User:
    wire = await request(rest, wire_models.UserResult, method="GET", path="api/v2/users/me")
    return convert(User, wire.user, ("user_id", "username"))


async def search_membership_candidates(
    rest: AsyncRestV2Executor, namespace_id: str, search_filter: str
) -> tuple[MembershipCandidate, ...]:
    path = f"api/v2/namespaces/{identifier(namespace_id)}/membership-candidates"
    wire = await request(
        rest, wire_models.CandidateList, method="GET", path=path, params={"search": search_filter}
    )
    return tuple(convert(MembershipCandidate, item, ("user_id", "username")) for item in wire.items)
