from __future__ import annotations

from dicehub._core.rest_v1 import RestRead
from dicehub.api_keys._graphql import (
    GetApiKeyData,
    ListApiKeyPermissionsData,
    ListApiKeysData,
)

REST_READS = {
    "ListApiKeys": RestRead(
        "namespaces/{namespaceId}/api-keys",
        ListApiKeysData,
        query=("beforeApiKeyId", "limit"),
    ),
    "GetApiKey": RestRead("namespaces/{namespaceId}/api-keys/{apiKeyId}", GetApiKeyData),
    "ListApiKeyPermissions": RestRead(
        "namespaces/{namespaceId}/api-key-permissions", ListApiKeyPermissionsData
    ),
}
