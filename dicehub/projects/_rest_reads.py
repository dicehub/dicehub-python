from __future__ import annotations

from dicehub._core.rest_v1 import PAGE, RestRead
from dicehub.projects._graphql import GetProjectByRouteData, GetProjectData, ListProjectsData
from dicehub.projects._member_graphql import (
    ListProjectRolesData,
    ListProjectTeamMembershipsData,
    ListProjectUserMembershipsData,
)

REST_READS = {
    "ListProjects": RestRead(
        "projects",
        ListProjectsData,
        query=("userId", "groupId", "searchFilter", "orderBy", "order", *PAGE),
    ),
    "GetProject": RestRead("projects/{projectId}", GetProjectData),
    "GetProjectByRoute": RestRead("projects/by-route", GetProjectByRouteData, query=("route",)),
    "ListProjectRoles": RestRead("projects/{projectId}/roles", ListProjectRolesData),
    "ListProjectUserMemberships": RestRead(
        "projects/{projectId}/user-memberships",
        ListProjectUserMembershipsData,
        query=("includeInherited", "searchFilter", *PAGE),
        member_order="user_id",
    ),
    "ListProjectTeamMemberships": RestRead(
        "projects/{projectId}/team-memberships",
        ListProjectTeamMembershipsData,
        query=("includeInherited", "deduplicate", "searchFilter", *PAGE),
        member_order="team_id",
    ),
}
