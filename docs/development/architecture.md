---
title: Architecture
description: Package boundaries and rules for extending dicehub-python.
read_when:
  - Adding a new API domain
  - Changing GraphQL transport, models, or CLI structure
---

# Architecture

The repository intentionally uses a top-level `dicehub/` package rather than a `src/` directory.
The distribution name is `dicehub-python`. Python imports and the CLI remain `dicehub`;
distribution metadata lookups and PyInstaller metadata collection use `dicehub-python`.

```text
CLI -> Client      -> sync domain service  -> GraphQLTransport      -> httpx.Client
       AsyncClient -> async domain service -> AsyncGraphQLTransport -> httpx.AsyncClient
```

Each domain, including groups, projects, apps, configurations, resources, storage, runs, teams,
templates, and users, is a vertical package:

```text
dicehub/projects/
├── __init__.py     # stable public exports
├── models.py       # public immutable models
├── service.py      # Python operations and input validation
├── async_service.py # asyncio operations with the same public contract
├── _graphql.py     # fixed documents and private wire models
├── _rest_reads.py  # fixed REST v1 routes for the queries
└── _validation.py  # domain validation when large enough to justify it
```

`client.py` and `async_client.py` each construct one matching transport and explicitly attach
services. `_core/graphql.py` and `_core/async_graphql.py` own HTTP lifecycle and fixed request
execution. They share origin, credential, response, and REST validation rules. `_core/status.py`
maps the common operation status. Domain code never constructs HTTP clients.

GraphQL is the default for all operations. `read_api="rest_v1"` puts a read executor between the
services and the transport. For each operation name in a domain `_rest_reads.py` table, the executor
in `_core/rest_v1.py` sends the fixed REST v1 request and puts the answer into the GraphQL envelope.
The service validates that envelope with its usual wire model, so both read APIs share one code path
for models and status errors. Operations without a table entry, which include all mutations, go to
GraphQL. There is no fallback between the two APIs. `dicehub/_rest_reads.py` joins the domain tables.
See [REST reads](../rest-reads.md) for the public behavior.

`_core/validation.py` owns shared ID, route, name, filter, and pagination checks. Domain validation
modules keep their existing call signatures and error messages. Runs use the GraphQL `Int` offset
limit; other list operations use the safe integer limit for GraphQL `Float`. Resource cursors accept
printable characters but reject an empty value; other cursors accept empty visible ASCII.

Internal imports target leaf modules to prevent facade cycles. Static service registration and
Python GraphQL constants keep wheel and PyInstaller behavior discoverable.

To add a domain:

1. define its public models;
2. add one fixed operation and strict wire response;
3. map each query to its REST v1 route, or record it as an exception in the REST read test;
4. implement a typed service method;
5. add matching sync and async methods and attach the services explicitly to both clients;
6. export the intended public surface;
7. add contract tests, docs, and an example when useful; and
8. add integration coverage for security-sensitive server authorization.
