"""Compare REST v1 reads with GraphQL on a running dicehub. All requests are read-only."""

from __future__ import annotations

import asyncio
import inspect
import os
from collections.abc import Iterator
from typing import Any

import httpx
import pytest

from dicehub import AsyncClient, Client, ConfigContentArea, ConfigContentType, DiceHubError
from tests.contract._rest_v1_openapi import committed_extract, extract

_Read = tuple[str, dict[str, Any]]


def _base_url() -> str:
    if os.environ.get("DICEHUB_LIVE_TEST") != "1":
        pytest.skip("Set DICEHUB_LIVE_TEST=1 to enable live requests.")
    return os.environ.get("DICEHUB_URL", "http://127.0.0.1:8080")


@pytest.mark.integration
@pytest.mark.live
def test_live_rest_v1_parameters_match_the_committed_rules() -> None:
    response = httpx.get(
        f"{_base_url().rstrip('/')}/api/v1/openapi.json", follow_redirects=False, trust_env=False
    )

    assert response.status_code == 200
    assert extract(response.json())["parameters"] == committed_extract()["parameters"]


@pytest.mark.integration
@pytest.mark.live
def test_live_rest_v1_reads_match_graphql() -> None:
    options: dict[str, Any] = {"base_url": _base_url()}
    if (api_key := os.environ.get("DICEHUB_API_KEY")) is not None:
        options["api_key"] = api_key
    elif (session_cookie := os.environ.get("DICEHUB_SESSION_COOKIE")) is not None:
        options["session_cookie"] = session_cookie
    else:
        pytest.skip("DICEHUB_API_KEY or DICEHUB_SESSION_COOKIE is not set.")
    project_id = os.environ.get("DICEHUB_LIVE_PROJECT_ID")
    if project_id is None:
        pytest.skip("Set DICEHUB_LIVE_PROJECT_ID to one visible immutable project ID.")

    async def async_project() -> Any:
        async with AsyncClient(**options, read_api="rest_v1") as client:
            return await client.projects.get(project_id=project_id)

    with Client(**options) as graphql, Client(**options, read_api="rest_v1") as rest:
        assert asyncio.run(async_project()) == graphql.projects.get(project_id=project_id)
        compare_reads(graphql, rest, project_id)


def compare_reads(graphql: Client, rest: Client, project_id: str) -> None:
    for name, arguments in _reads(graphql, project_id):
        expected = _pages(graphql, name, arguments)
        assert _pages(rest, name, arguments) == expected, f"{name} {arguments}"

    # REST lists only the templates that the credential can view.
    visible = rest.templates.list(limit=50)
    templates = graphql.templates.list(limit=50)
    assert visible.count <= templates.count
    if templates.count <= 50:
        assert all(row in templates.templates for row in visible.templates)

    # REST uses another row order here, because one user can have more than one row.
    members = "projects.list_user_members"
    page = _outcome(graphql, members, {"project_id": project_id, "limit": 50})
    if not isinstance(page, str) and page.count <= 50:
        pages = _pages(rest, members, {"project_id": project_id})
        rows = [row for part in pages for row in part.memberships]
        assert {part.count for part in pages} == {page.count}
        assert len({row.membership_id for row in rows}) == len(rows) == min(3, page.count)
        assert all(row in page.memberships for row in rows)


def _reads(client: Client, project_id: str) -> Iterator[_Read]:
    """Yield reads for the project and for a few records that the credential can find."""
    yield "auth.context", {}
    yield "users.me", {}
    yield "runs.list_machine_types", {}
    yield "projects.list", {}
    yield "groups.list", {}
    for template in _rows(client, "templates.list", {}):
        yield "templates.get", {"template_id": template.template_id}
        if template.route is not None:
            yield "templates.get_by_route", {"route": template.route}

    project = client.projects.get(project_id=project_id)
    groups = _rows(client, "groups.list", {})
    apps = _rows(client, "apps.list", {"project_id": project_id})
    namespaces = [("projects", {"project_id": project_id}, project.route)]
    namespaces += [("groups", {"group_id": group.group_id}, group.route) for group in groups]
    namespaces += [("apps", {"app_id": app.app_id}, app.route) for app in apps]
    for service, namespace, route in namespaces:
        yield f"{service}.get", namespace
        yield f"{service}.get_by_route", {"route": route}
        yield f"{service}.list_roles", namespace
        yield f"{service}.list_user_members", {**namespace, "include_inherited": False}
        yield f"{service}.list_team_members", {**namespace, "deduplicate": True}

    members = {"project_id": project_id}
    for row in _rows(client, "projects.list_user_members", members):
        candidate = {"namespace_id": project_id, "username": row.user.username}
        yield "users.resolve_membership_candidate", candidate
    for row in _rows(client, "projects.list_team_members", members):
        yield "teams.get_by_route", {"route": row.team.route}

    keys = {"namespace_id": project_id}
    yield "api_keys.list_permissions", keys
    yield "api_keys.list", keys
    api_keys = _outcome(client, "api_keys.list", keys)
    for key in () if isinstance(api_keys, str) else api_keys[:3]:
        yield "api_keys.get", {**keys, "api_key_id": key.api_key_id}

    for published in (None, True, False):
        yield "apps.list", {"project_id": project_id, "is_published": published}
    for app in apps:
        yield from _app_reads(client, app.app_id)

    runs = {"namespace_id": project_id, "include_descendants": True}
    yield "runs.list", runs
    for run in _rows(client, "runs.list", runs):
        yield "runs.get", {"run_id": run.run_id}
        yield "runs.status", {"run_id": run.run_id}


def _app_reads(client: Client, app_id: str) -> Iterator[_Read]:
    yield "configs.list", {"app_id": app_id}
    for config in _rows(client, "configs.list", {"app_id": app_id}):
        yield "configs.get", {"config_id": config.config_id}
        for area in ConfigContentArea:
            content = {"config_id": config.config_id, "area": area, "recursive": True}
            yield "configs.list_content", content
            for entry in _rows(client, "configs.list_content", content):
                if entry.resource_type is ConfigContentType.TEXT:
                    yield "configs.get_text", {"config_id": config.config_id, "path": entry.path}

    resources = {"namespace_id": app_id, "recursive": True}
    yield "resources.list", resources
    for resource in _rows(client, "resources.list", resources):
        path = resource.key.removeprefix("data/")
        yield "resources.get", {"resource_id": resource.resource_id}
        yield "resources.get_by_key", {"namespace_id": app_id, "path": path}


def _outcome(client: Client, name: str, arguments: dict[str, Any]) -> Any:
    """Return the result, or the stable error code."""
    service, method = name.split(".")
    try:
        return getattr(getattr(client, service), method)(**arguments)
    except DiceHubError as error:
        return error.code


def _pages(client: Client, name: str, arguments: dict[str, Any]) -> list[Any]:
    """Return one result, or up to three pages of one row. Each client uses its own cursor."""
    service, method = name.split(".")
    if "limit" not in inspect.signature(getattr(getattr(client, service), method)).parameters:
        return [_outcome(client, name, arguments)]
    pages = [_outcome(client, name, {**arguments, "limit": 1})]
    while len(pages) < 3 and not isinstance(pages[-1], str) and len(pages) < pages[-1].count:
        following = {"offset": len(pages), "limit": 1, "cursor": pages[-1].cursor}
        pages.append(_outcome(client, name, {**arguments, **following}))
    return pages


def _rows(client: Client, name: str, arguments: dict[str, Any]) -> tuple[Any, ...]:
    page = _outcome(client, name, {**arguments, "limit": 3})
    if isinstance(page, str):
        return ()
    (rows,) = (value for _, value in page if isinstance(value, tuple))
    return rows
