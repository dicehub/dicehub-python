from __future__ import annotations

from dicehub._core.rest_v1 import PAGE, RestRead
from dicehub.runs._graphql import GetRunData, GetRunStatusData, ListRunsData
from dicehub.runs._machine_types import ListMachinePricesData, ListMachineTypesData

# GetRunResultFolder stays on GraphQL. It is one step of the S3 credential request.
REST_READS = {
    "ListRuns": RestRead(
        "namespaces/{namespaceId}/runs",
        ListRunsData,
        query=("includeDescendants", "appId", "runTypes", "states", "orderBy", "order", *PAGE),
        names={"includeDescendants": "deep", "runTypes": "runType", "states": "state"},
    ),
    "GetRun": RestRead("runs/{runId}", GetRunData),
    "GetRunStatus": RestRead("runs/{runId}", GetRunStatusData),
    "ListMachineTypes": RestRead("machine-types", ListMachineTypesData),
    "ListMachinePrices": RestRead("products", ListMachinePricesData, query=("productIds",)),
}
