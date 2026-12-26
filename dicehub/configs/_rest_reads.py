from __future__ import annotations

from dicehub._core.rest_v1 import PAGE, RestRead
from dicehub.configs._graphql import (
    GetConfigData,
    GetConfigTextData,
    ListConfigContentData,
    ListConfigsData,
)

REST_READS = {
    "ListConfigs": RestRead(
        "apps/{appId}/configs",
        ListConfigsData,
        query=("searchFilter", "order", *PAGE),
        constants=(("orderBy", "config_id"),),
    ),
    "GetConfig": RestRead("configs/{configId}", GetConfigData),
    "ListConfigContent": RestRead(
        "configs/{configId}/content",
        ListConfigContentData,
        query=("area", "path", "deep", "order", *PAGE),
    ),
    "GetConfigText": RestRead("configs/{configId}/text", GetConfigTextData, query=("path",)),
}
