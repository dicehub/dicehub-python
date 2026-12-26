from __future__ import annotations

from dicehub._core.rest_v1 import PAGE, RestRead
from dicehub.groups._graphql import GetGroupByRouteData, GetGroupData, ListGroupsData
from dicehub.groups._member_graphql import (
    ListGroupRolesData,
    ListGroupTeamMembershipsData,
    ListGroupUserMembershipsData,
)

REST_READS = {
    "ListGroups": RestRead(
        "groups",
        ListGroupsData,
        query=("userId", "parentId", "searchFilter", "orderBy", "order", *PAGE),
    ),
    "GetGroup": RestRead("groups/{groupId}", GetGroupData),
    "GetGroupByRoute": RestRead("groups/by-route", GetGroupByRouteData, query=("route",)),
    "ListGroupRoles": RestRead("groups/{groupId}/roles", ListGroupRolesData),
    "ListGroupUserMemberships": RestRead(
        "groups/{groupId}/user-memberships",
        ListGroupUserMembershipsData,
        query=("includeInherited", "deduplicate", "searchFilter", *PAGE),
        member_order="user_id",
    ),
    "ListGroupTeamMemberships": RestRead(
        "groups/{groupId}/team-memberships",
        ListGroupTeamMembershipsData,
        query=("includeInherited", "deduplicate", "searchFilter", *PAGE),
        member_order="team_id",
    ),
}
