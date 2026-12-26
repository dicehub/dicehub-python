---
title: REST reads
description: Send SDK read operations to the dicehub REST v1 API instead of GraphQL.
read_when:
  - Choosing between GraphQL and REST for read operations
  - Replacing the removed rest_v2 client options
  - Finding out why a REST read and a GraphQL read differ
---

# REST reads

`Client` and `AsyncClient` use GraphQL by default. Pass `read_api="rest_v1"` to send read operations
to the REST API below `/api/v1`:

```python
import os

import dicehub as dh

with dh.Client(
    api_key=os.environ["DICEHUB_API_KEY"],
    read_api="rest_v1",
) as client:
    page = client.projects.list(limit=20)
```

Methods, parameters, models, and API-key permissions stay the same. The CLI always uses GraphQL.
See the [project list example](../examples/list_projects_rest.py).

The server must provide the REST v1 read routes. If a route is missing, the SDK raises `HTTPError`
with status 404. The SDK never repeats a failed REST read through GraphQL.

## Operations

| Operation | API with `read_api="rest_v1"` |
| --- | --- |
| Methods that read records, for example `get()`, `list()`, and `list_roles()` | REST v1 |
| `runs.status()`, `runs.wait()`, and `runs.watch()` | REST v1 |
| `configs.get_text()` | REST v1 |
| `resources.get_text()` | GraphQL |
| `runs.get_result_s3_credentials()` and `runs.get_result_folder()` | GraphQL |
| `runs.list_logs()` and `runs.get_log()` | GraphQL to find the run; other requests can use REST v1 |
| All `studies` methods | GraphQL |
| File uploads and downloads | REST v1, also without this option |
| Other methods that change records | GraphQL |

## Differences from GraphQL reads

- **Errors:** a request that the server refuses raises `APIError`. GraphQL reads can raise
  `GraphQLError` for the same request, for example when a cursor is malformed.
- **Record types:** an ID or route must belong to the record type of the method. For example,
  `groups.list_roles()` refuses a project ID.
- **Templates:** `templates.list()` returns only templates that the credential can view.
- **Member lists:** a list that includes inherited members without `deduplicate=True` is sorted by
  the creation time of the membership, not by user or team ID.
- **Cursors:** use a cursor only with the read API that returned it.
- **Response size:** REST responses can have fields that the SDK models do not have. The SDK ignores
  these fields. For most reads it accepts responses up to 4 MiB; the GraphQL limit is 64 KiB.
- **Request URLs:** search filters, routes, paths, and cursors are part of the URL. Servers and
  proxies can write them to access logs and can refuse a very long URL.

## Replace the `rest_v2` options

Versions 0.11.0 and 0.11.1 had the experimental client options `api_protocol="rest_v2"` and
`project_reads="rest_v2"`. They needed an `/api/v2` API that dicehub did not release. The SDK now
raises `ConfigurationError` for both. Remove the option to use GraphQL, or use
`read_api="rest_v1"` for REST reads. There is no REST option for methods that change data.
