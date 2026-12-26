"""Each REST v1 read sends a documented request and gives the same result as GraphQL."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

import dicehub
from dicehub import (
    AppOrderField,
    AsyncClient,
    Client,
    ConfigContentArea,
    GroupOrderField,
    ProjectOrderField,
    ResourceType,
    RunOrderField,
    RunState,
    RunType,
    SortOrder,
    TemplateOrderField,
    TemplateType,
)
from dicehub._rest_reads import REST_READS
from tests.contract._rest_v1 import CLIENT_TYPES, run_call
from tests.contract._rest_v1_openapi import checked_request, committed_extract

_CONTRACT = committed_extract()
_RUN_ID = "11111111-2222-4333-8444-555555555555"
_RESOURCE_ID = "a4d5fcbe-c20c-4a16-96d4-a5fb4da43347"
_PAGE: dict[str, Any] = {"offset": 2, "limit": 1, "cursor": "opaque+cursor/=="}
_LIST: dict[str, Any] = {"search_filter": "wind & 50%", "order": SortOrder.DESC, **_PAGE}

_INFO = {"offset": 2, "count": 1, "cursor": "next+cursor/=="}
_APP = {
    "appId": "123",
    "projectId": "456",
    "name": "Example app",
    "displayRoute": "/Example/Project/App",
    "route": "/example/project/app",
    "visibility": "PRIVATE",
    "appType": "REGULAR",
    "description": "An example app",
    "templateId": "9",
    "templateName": "Example template",
    "templateVersion": "v1",
    "templateSlug": "example",
    "iconPath": "templates/example/icon.svg",
    "previewUrl": "https://preview.example.org",
}
_TEMPLATE = {
    **_CONTRACT["examples"]["templates/{templateId}"],
    "tags": [{"tagId": "7", "tag": "openfoam"}],
}
_MACHINE_PRICE = {"baseAmount": "0.02", "amount": "0.01", "currency": "credits", "vatRate": "0"}
_BODIES: dict[str, Any] = {
    **_CONTRACT["examples"],
    # The documented examples of these routes are empty, partial, or for another identity.
    "apps/by-route": _APP,
    "apps/{appId}": _APP,
    "auth/context": {"identityMode": "SESSION"},
    "products": [{"productId": "dh1_1x", "productType": "machine", "price": _MACHINE_PRICE}],
    "projects/{projectId}/apps": {"apps": [_APP], "info": _INFO},
    "templates": {"templates": [_TEMPLATE], "info": _INFO},
    "templates/by-route": _TEMPLATE,
    "templates/{templateId}": _TEMPLATE,
}

# Each entry: the documented route of each GraphQL operation, and the public read.
_READS: tuple[tuple[dict[str, str], Callable[[Any], Any]], ...] = (
    ({"GetAuthContext": "auth/context"}, lambda client: client.auth.context()),
    ({"WhoAmI": "users/me"}, lambda client: client.users.me()),
    (
        {"SearchMembershipCandidates": "namespaces/{namespaceId}/membership-candidates"},
        lambda client: client.users.resolve_membership_candidate(
            namespace_id="123", username="example-user"
        ),
    ),
    (
        {"GetTeamByRoute": "teams/by-route"},
        lambda client: client.teams.get_by_route(route="/example/team"),
    ),
    (
        {"ListApiKeys": "namespaces/{namespaceId}/api-keys"},
        lambda client: client.api_keys.list(namespace_id="123"),
    ),
    (
        {"GetApiKey": "namespaces/{namespaceId}/api-keys/{apiKeyId}"},
        lambda client: client.api_keys.get(namespace_id="123", api_key_id="456"),
    ),
    (
        {"ListApiKeyPermissions": "namespaces/{namespaceId}/api-key-permissions"},
        lambda client: client.api_keys.list_permissions(namespace_id="123"),
    ),
    (
        {"ListGroups": "groups"},
        lambda client: client.groups.list(
            user_id="7", parent_id="100", order_by=GroupOrderField.CREATED_AT, **_LIST
        ),
    ),
    ({"GetGroup": "groups/{groupId}"}, lambda client: client.groups.get(group_id="123")),
    (
        {"GetGroupByRoute": "groups/by-route"},
        lambda client: client.groups.get_by_route(route="/example/group"),
    ),
    (
        {"ListGroupRoles": "groups/{groupId}/roles"},
        lambda client: client.groups.list_roles(group_id="123"),
    ),
    (
        {"ListGroupUserMemberships": "groups/{groupId}/user-memberships"},
        lambda client: client.groups.list_user_members(
            group_id="123", deduplicate=True, search_filter="alex", **_PAGE
        ),
    ),
    (
        {"ListGroupTeamMemberships": "groups/{groupId}/team-memberships"},
        lambda client: client.groups.list_team_members(
            group_id="123", deduplicate=True, search_filter="team", **_PAGE
        ),
    ),
    (
        {"ListProjects": "projects"},
        lambda client: client.projects.list(
            user_id="7", group_id="100", order_by=ProjectOrderField.UPDATED_AT, **_LIST
        ),
    ),
    (
        {"GetProject": "projects/{projectId}"},
        lambda client: client.projects.get(project_id="123"),
    ),
    (
        {"GetProjectByRoute": "projects/by-route"},
        lambda client: client.projects.get_by_route(route="/org/日本語?x=1&route=/other#fragment"),
    ),
    (
        {"ListProjectRoles": "projects/{projectId}/roles"},
        lambda client: client.projects.list_roles(project_id="123"),
    ),
    (
        {"ListProjectUserMemberships": "projects/{projectId}/user-memberships"},
        lambda client: client.projects.list_user_members(
            project_id="123", include_inherited=False, search_filter="alex", **_PAGE
        ),
    ),
    (
        {"ListProjectTeamMemberships": "projects/{projectId}/team-memberships"},
        lambda client: client.projects.list_team_members(
            project_id="123", deduplicate=True, search_filter="team", **_PAGE
        ),
    ),
    (
        {"ListApps": "projects/{projectId}/apps"},
        lambda client: client.apps.list(
            project_id="456", order_by=AppOrderField.CREATED_AT, is_published=True, **_LIST
        ),
    ),
    ({"GetApp": "apps/{appId}"}, lambda client: client.apps.get(app_id="123")),
    (
        {"GetAppByRoute": "apps/by-route"},
        lambda client: client.apps.get_by_route(route="/example/project/app"),
    ),
    ({"ListAppRoles": "apps/{appId}/roles"}, lambda client: client.apps.list_roles(app_id="123")),
    (
        {"ListAppUserMemberships": "apps/{appId}/user-memberships"},
        lambda client: client.apps.list_user_members(
            app_id="123", include_inherited=False, search_filter="alex", **_PAGE
        ),
    ),
    (
        {"ListAppTeamMemberships": "apps/{appId}/team-memberships"},
        lambda client: client.apps.list_team_members(
            app_id="123", deduplicate=True, search_filter="team", **_PAGE
        ),
    ),
    (
        {"ListConfigs": "apps/{appId}/configs"},
        lambda client: client.configs.list(app_id="456", **_LIST),
    ),
    ({"GetConfig": "configs/{configId}"}, lambda client: client.configs.get(config_id="123")),
    (
        {"ListConfigContent": "configs/{configId}/content"},
        lambda client: client.configs.list_content(
            config_id="123",
            area=ConfigContentArea.TEXTS,
            path="system",
            recursive=True,
            order=SortOrder.DESC,
            **_PAGE,
        ),
    ),
    (
        {"GetConfigText": "configs/{configId}/text"},
        lambda client: client.configs.get_text(config_id="123", path="system/controlDict"),
    ),
    (
        {"GetResource": "resources/{resourceId}"},
        lambda client: client.resources.get(resource_id=_RESOURCE_ID),
    ),
    (
        {"GetResourceByKey": "namespaces/{namespaceId}/resources/by-key"},
        lambda client: client.resources.get_by_key(namespace_id="123", path="model.txt"),
    ),
    (
        {"ListResources": "namespaces/{namespaceId}/resources"},
        lambda client: client.resources.list(
            namespace_id="123",
            path="input",
            resource_type=ResourceType.FILE,
            recursive=True,
            **_LIST,
        ),
    ),
    (
        {"ListRuns": "namespaces/{namespaceId}/runs"},
        lambda client: client.runs.list(
            namespace_id="456",
            include_descendants=True,
            app_id="123",
            run_types=[RunType.REGULAR, RunType.EXTRA],
            states=[RunState.FINISHED, RunState.CANCELED],
            order_by=RunOrderField.UPDATED_AT,
            order=SortOrder.ASC,
            **_PAGE,
        ),
    ),
    ({"GetRun": "runs/{runId}"}, lambda client: client.runs.get(run_id=_RUN_ID)),
    ({"GetRunStatus": "runs/{runId}"}, lambda client: client.runs.status(run_id=_RUN_ID)),
    (
        {"ListMachineTypes": "machine-types", "ListMachinePrices": "products"},
        lambda client: client.runs.list_machine_types(),
    ),
    (
        {"ListTemplates": "templates"},
        lambda client: client.templates.list(
            template_type=TemplateType.APP_TEMPLATE,
            tags=["openfoam", "cfd"],
            order_by=TemplateOrderField.UPDATED_AT,
            **_LIST,
        ),
    ),
    (
        {"GetTemplate": "templates/{templateId}"},
        lambda client: client.templates.get(template_id="123"),
    ),
    (
        {"GetTemplateByRoute": "templates/by-route"},
        lambda client: client.templates.get_by_route(route="/templates/example"),
    ),
)


@pytest.mark.parametrize("client_type", CLIENT_TYPES)
@pytest.mark.parametrize(
    ("routes", "read"), [pytest.param(*entry, id="-".join(entry[0])) for entry in _READS]
)
def test_rest_read_matches_graphql(
    routes: dict[str, str],
    read: Callable[[Any], Any],
    client_type: type[Client] | type[AsyncClient],
) -> None:
    rest_requests: list[tuple[str, dict[str, list[str]]]] = []
    graphql_requests: list[tuple[str, dict[str, list[str]]]] = []

    def rest(request: httpx.Request) -> httpx.Response:
        path, arguments = checked_request(request, _CONTRACT)
        rest_requests.append((path, arguments))
        return httpx.Response(200, json=_BODIES[path])

    def graphql(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        path = routes[payload["operationName"]]
        data, arguments = _graphql_answer(path, payload)
        graphql_requests.append((path, arguments))
        return httpx.Response(200, json={"data": data})

    assert run_call(client_type, rest, read) == run_call(
        client_type, graphql, read, read_api="graphql"
    )
    assert rest_requests == graphql_requests


def test_each_query_has_a_rest_read_or_is_a_known_exception() -> None:
    queries = {
        name
        for path in Path(dicehub.__file__).parent.rglob("*.py")
        for name in re.findall(r"^query (\w+)", path.read_text(encoding="utf-8"), re.MULTILINE)
    }

    assert queries - REST_READS.keys() == {
        "GetResourceText",
        "GetRunOutputFolder",
        "GetRunOutputPaths",
        "GetRunResultFolder",
        "GetStudy",
        "ListRunLogs",
        "ListStudies",
    }
    assert REST_READS.keys() == {name for routes, _ in _READS for name in routes}


def _graphql_answer(
    path: str, payload: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """Read the query text like a GraphQL server: select the fields and resolve the arguments."""
    match = re.fullmatch(
        r"query \w+[^{]*\{\s*(\w+)\s*\{\s*(\w+)\s*(?:\((.*?)\))?\s*\{(.*)\}\s*\}\s*\}",
        re.sub(r"#.*", "", payload["query"]).strip(),
        re.DOTALL,
    )
    assert match is not None
    domain, operation, arguments, text = match.groups()
    selection = _selection(iter(re.findall(r"[{}]|\w+", text)))
    del selection["status"]
    body = _BODIES[path]
    if not (isinstance(body, dict) and selection.keys() <= body.keys()):
        (name,) = selection
        body = {name: body}

    resolved: dict[str, list[str]] = {}
    for name, value in re.findall(r"(\w+):\s*([^,\s]+)", arguments or ""):
        value = payload["variables"][value[1:]] if value.startswith("$") else value.strip('"')
        values = value if isinstance(value, list) else [value]
        if texts := [_text(item) for item in values if item is not None]:
            resolved[name] = texts
    if f"{path}?appFields" in _CONTRACT["parameters"]:
        # REST v1 returns the app fields that the request names.
        resolved["appFields"] = list(selection.get("app") or selection["apps"])

    status = {"succeeded": True, "error": None}
    return {domain: {operation: {"status": status, **_selected(selection, body)}}}, resolved


def _selection(tokens: Iterator[str]) -> dict[str, Any]:
    selection: dict[str, Any] = {}
    name = ""
    for token in tokens:
        if token == "}":
            break
        if token == "{":
            selection[name] = _selection(tokens)
        else:
            name = token
            selection[name] = {}
    return selection


def _selected(selection: dict[str, Any], value: Any) -> Any:
    if isinstance(value, list):
        assert value, "An empty list proves nothing"
        return [_selected(selection, item) for item in value]
    if not selection or value is None:
        return value
    return {name: _selected(fields, value[name]) for name, fields in selection.items()}


def _text(value: object) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    return str(int(value)) if isinstance(value, float) else str(value)
