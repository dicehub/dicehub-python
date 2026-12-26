from __future__ import annotations

from dicehub._core.rest_v1 import RestRead
from dicehub.users._graphql import SearchMembershipCandidatesData, WhoAmIData

REST_READS = {
    "WhoAmI": RestRead("users/me", WhoAmIData),
    "SearchMembershipCandidates": RestRead(
        "namespaces/{namespaceId}/membership-candidates",
        SearchMembershipCandidatesData,
        query=("searchFilter",),
    ),
}
