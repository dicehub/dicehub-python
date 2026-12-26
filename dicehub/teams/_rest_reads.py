from __future__ import annotations

from dicehub._core.rest_v1 import RestRead
from dicehub.teams._graphql import GetTeamByRouteData

REST_READS = {
    "GetTeamByRoute": RestRead("teams/by-route", GetTeamByRouteData, query=("route",)),
}
