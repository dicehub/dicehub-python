"""Optional REST v1 reads. Domain services, wire models, and public models stay the same."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from functools import cache
from typing import Any, Literal, get_args, get_origin

from pydantic import BaseModel

from dicehub._core.async_graphql import AsyncGraphQLTransport
from dicehub._core.graphql import _MAX_RESPONSE_BYTES, GraphQLResult, GraphQLTransport
from dicehub.errors import ConfigurationError, ProtocolError

ReadApi = Literal["graphql", "rest_v1"]

PAGE = ("offset", "limit", "cursor")

# REST v1 also returns fields that the SDK does not request, such as long descriptions.
_MAX_REST_READ_BYTES = 4 * 1024 * 1024
_PLACEHOLDER = re.compile(r"\{(\w+)\}")
_PATH_ID = re.compile(r"[0-9a-f]+(?:-[0-9a-f]+)*")


@dataclass(frozen=True)
class RestRead:
    """One fixed REST v1 route that returns the same data as one GraphQL query."""

    path: str
    response: type[BaseModel]
    query: tuple[str, ...] = ()
    """GraphQL variables that become query parameters. Path placeholders are separate."""
    names: Mapping[str, str] = field(default_factory=dict)
    """REST parameter names that differ from the GraphQL variable names."""
    constants: tuple[tuple[str, str], ...] = ()
    none_values: Mapping[str, str] = field(default_factory=dict)
    """Text for a variable without a value. Other empty variables are not sent."""
    member_order: Literal["user_id", "team_id"] | None = None


class RestReadExecutor:
    """Send mapped reads to REST v1 and all other operations to GraphQL."""

    def __init__(self, transport: GraphQLTransport, reads: Mapping[str, RestRead]) -> None:
        self._transport = transport
        self._reads = reads
        self.upload_binary = transport.upload_binary
        self.download_binary = transport.download_binary

    def execute(
        self,
        *,
        operation_name: str,
        query: str,
        variables: dict[str, object] | None = None,
        max_response_bytes: int = _MAX_RESPONSE_BYTES,
        timeout_cap: float | None = None,
    ) -> GraphQLResult:
        read = self._reads.get(operation_name)
        if read is None:
            return self._transport.execute(
                operation_name=operation_name,
                query=query,
                variables=variables,
                max_response_bytes=max_response_bytes,
                timeout_cap=timeout_cap,
            )
        path, params = rest_request(read, variables or {})
        body = self._transport.get_rest_v1(
            path=path,
            params=params,
            max_response_bytes=max(max_response_bytes, _MAX_REST_READ_BYTES),
            timeout_cap=timeout_cap,
        )
        return GraphQLResult(data=graphql_data(read, body))


class AsyncRestReadExecutor:
    """Send mapped reads to REST v1 and all other operations to GraphQL."""

    def __init__(self, transport: AsyncGraphQLTransport, reads: Mapping[str, RestRead]) -> None:
        self._transport = transport
        self._reads = reads
        self.upload_binary = transport.upload_binary
        self.download_binary = transport.download_binary

    async def execute(
        self,
        *,
        operation_name: str,
        query: str,
        variables: dict[str, object] | None = None,
        max_response_bytes: int = _MAX_RESPONSE_BYTES,
        timeout_cap: float | None = None,
    ) -> GraphQLResult:
        read = self._reads.get(operation_name)
        if read is None:
            return await self._transport.execute(
                operation_name=operation_name,
                query=query,
                variables=variables,
                max_response_bytes=max_response_bytes,
                timeout_cap=timeout_cap,
            )
        path, params = rest_request(read, variables or {})
        body = await self._transport.get_rest_v1(
            path=path,
            params=params,
            max_response_bytes=max(max_response_bytes, _MAX_REST_READ_BYTES),
            timeout_cap=timeout_cap,
        )
        return GraphQLResult(data=graphql_data(read, body))


def validate_read_options(read_api: object, api_protocol: object, project_reads: object) -> None:
    if api_protocol != "graphql" or project_reads != "graphql":
        raise ConfigurationError(
            "The api_protocol and project_reads options are no longer supported because dicehub "
            'has no REST v2 API. Use read_api="rest_v1" for REST reads.'
        )
    if read_api not in ("graphql", "rest_v1"):
        raise ConfigurationError('The read_api option must be "graphql" or "rest_v1".')


def rest_request(
    read: RestRead, variables: Mapping[str, object]
) -> tuple[str, tuple[tuple[str, str], ...]]:
    """Return the fixed path and the query parameters for one read."""
    placeholders = _PLACEHOLDER.findall(read.path)
    if set(variables) != {*placeholders, *read.query}:
        raise ConfigurationError("The REST read does not support these request values.")

    path = f"api/v1/{read.path}"
    for name in placeholders:
        value = variables[name]
        if not isinstance(value, str) or _PATH_ID.fullmatch(value) is None:
            raise ConfigurationError("The REST request ID is invalid.")
        path = path.replace(f"{{{name}}}", value)

    params = list(read.constants)
    for name in read.query:
        value = variables[name]
        if value is None:
            value = read.none_values.get(name)
        params += [(read.names.get(name, name), text) for text in _texts(value)]
    if "offset" in read.query:
        params.append(("ahead", "1"))
    if read.member_order is not None:
        # REST v1 rejects a cursor in ID order when one member can have more than one row.
        one_row = not variables["includeInherited"] or variables.get("deduplicate")
        params += [("orderBy", read.member_order if one_row else "created_at"), ("order", "ASC")]
    return path, tuple(params)


def _texts(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [text for item in value for text in _texts(item)]
    if isinstance(value, Enum):
        return _texts(value.value)
    if isinstance(value, bool):
        return ["true" if value else "false"]
    if isinstance(value, str | int):
        return [str(value)]
    if isinstance(value, float) and value.is_integer():
        return [str(int(value))]
    raise ConfigurationError("The REST request value is invalid.")


def graphql_data(read: RestRead, body: Any) -> dict[str, Any]:
    """Put a REST v1 body into the GraphQL envelope that the wire model expects."""
    (domain,) = _fields(read.response)
    (operation,) = _fields(domain.model)
    values = [item for item in _fields(operation.model) if item.name != "status"]
    if len(values) == 1 and (values[0].many or values[0].model is not None):
        body = {values[0].name: body}
    payload = {"status": {"succeeded": True, "error": None}, **_selected(values, body)}
    return {domain.name: {operation.name: payload}}


@dataclass(frozen=True)
class _Field:
    name: str
    model: type[BaseModel] | None
    many: bool


@cache
def _fields(model: type[BaseModel] | None) -> tuple[_Field, ...]:
    fields = model.model_fields if model is not None else {}
    return tuple(
        _Field(info.alias or name, *_shape(info.annotation)) for name, info in fields.items()
    )


def _shape(annotation: Any) -> tuple[type[BaseModel] | None, bool]:
    if get_origin(annotation) is list:
        return _shape(get_args(annotation)[0])[0], True
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation, False
    for option in get_args(annotation):
        model, many = _shape(option)
        if many or model is not None:
            return model, many
    return None, False


def _selected(fields: tuple[_Field, ...] | list[_Field], value: Any) -> dict[str, Any]:
    """Keep only the wire fields. An absent field must not become an empty default."""
    if not isinstance(value, dict) or any(item.name not in value for item in fields):
        raise ProtocolError("dicehub returned an incompatible REST response.")
    selected = {}
    for item in fields:
        content = value[item.name]
        if item.model is not None and content is not None:
            nested = _fields(item.model)
            if not item.many:
                content = _selected(nested, content)
            elif isinstance(content, list):
                content = [_selected(nested, entry) for entry in content]
        selected[item.name] = content
    return selected
