from __future__ import annotations

from dicehub._core.rest_v1 import PAGE, RestRead
from dicehub.resources._graphql import (
    GetResourceByKeyData,
    GetResourceData,
    ListResourcesData,
)

# GetResourceText stays on GraphQL. The REST v1 route needs a stronger permission.
REST_READS = {
    "GetResource": RestRead("resources/{resourceId}", GetResourceData),
    "GetResourceByKey": RestRead(
        "namespaces/{namespaceId}/resources/by-key", GetResourceByKeyData, query=("key",)
    ),
    "ListResources": RestRead(
        "namespaces/{namespaceId}/resources",
        ListResourcesData,
        query=("path", "resourceType", "searchFilter", "deep", "order", *PAGE),
        constants=(("orderBy", "key"),),
    ),
}
