from __future__ import annotations

from dicehub._core.rest_v1 import PAGE, RestRead
from dicehub.templates._graphql import (
    GetTemplateByRouteData,
    GetTemplateData,
    ListTemplatesData,
)

REST_READS = {
    "ListTemplates": RestRead(
        "templates",
        ListTemplatesData,
        query=("searchFilter", "templateType", "tags", "orderBy", "order", *PAGE),
    ),
    "GetTemplate": RestRead("templates/{templateId}", GetTemplateData),
    "GetTemplateByRoute": RestRead("templates/by-route", GetTemplateByRouteData, query=("route",)),
}
