from __future__ import annotations

from pydantic import BaseModel

from dicehub._core.rest_v1 import PAGE, RestRead
from dicehub.apps._graphql import (
    AppDetailPayload,
    AppPayload,
    GetAppByRouteData,
    GetAppData,
    ListAppsData,
)
from dicehub.apps._member_graphql import (
    ListAppRolesData,
    ListAppTeamMembershipsData,
    ListAppUserMembershipsData,
)


def _app_fields(model: type[BaseModel]) -> tuple[tuple[str, str], ...]:
    """Request the same app fields as the GraphQL query."""
    return tuple(("appFields", info.alias or name) for name, info in model.model_fields.items())


REST_READS = {
    "ListApps": RestRead(
        "projects/{projectId}/apps",
        ListAppsData,
        query=("searchFilter", "orderBy", "order", *PAGE, "isPublished"),
        constants=_app_fields(AppPayload),
        none_values={"isPublished": "all"},
    ),
    "GetApp": RestRead("apps/{appId}", GetAppData, constants=_app_fields(AppDetailPayload)),
    "GetAppByRoute": RestRead(
        "apps/by-route",
        GetAppByRouteData,
        query=("route",),
        constants=_app_fields(AppDetailPayload),
    ),
    "ListAppRoles": RestRead("apps/{appId}/roles", ListAppRolesData),
    "ListAppUserMemberships": RestRead(
        "apps/{appId}/user-memberships",
        ListAppUserMembershipsData,
        query=("includeInherited", "searchFilter", *PAGE),
        member_order="user_id",
    ),
    "ListAppTeamMemberships": RestRead(
        "apps/{appId}/team-memberships",
        ListAppTeamMembershipsData,
        query=("includeInherited", "deduplicate", "searchFilter", *PAGE),
        member_order="team_id",
    ),
}
