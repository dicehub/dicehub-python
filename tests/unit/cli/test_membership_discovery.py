from __future__ import annotations

import json
import secrets
from functools import partial

import httpx
import pytest
from typer.testing import CliRunner

from dicehub import Client, cli
from dicehub.cli.commands import app, discovery, group, project

runner = CliRunner()


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    calls: list[dict[str, object]] = []
    status = {"succeeded": True, "error": None}

    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body)
        op = body["operationName"]
        if op == "SearchMembershipCandidates":
            users = [{"userId": "7", "username": "Ada"}, {"userId": "8", "username": "adam"}]
            payload = {"status": status, "candidates": users}
            data = {"users": {"searchMembershipCandidates": payload}}
        elif op == "GetTeamByRoute":
            team = {
                "teamId": "11",
                "groupId": "73",
                "name": "Solvers",
                "displayRoute": "research / Solvers",
                "route": "/research/solvers",
            }
            data = {"teams": {"getTeamByRoute": {"status": status, "team": team}}}
        else:
            scope = {
                "ListGroupRoles": "Group",
                "ListProjectRoles": "Project",
                "ListAppRoles": "App",
            }[op]
            roles = [{"roleId": "3", "name": "MEMBER"}, {"roleId": "4", "name": "EDITOR"}]
            data = {
                scope.lower() + "s": {f"listRolesBy{scope}Id": {"roles": roles, "status": status}}
            }
        return httpx.Response(200, json={"data": data})

    monkeypatch.delenv("DICEHUB_SESSION_COOKIE", raising=False)
    monkeypatch.setenv("DICEHUB_URL", "https://dicehub.test")
    monkeypatch.setenv("DICEHUB_API_KEY", secrets.token_urlsafe())
    for module in (app, group, project, discovery):
        monkeypatch.setattr(
            module, "Client", partial(Client, transport=httpx.MockTransport(handle))
        )
    return calls


@pytest.mark.parametrize(
    ("args", "data", "text"),
    [
        (
            ["user", "search", "73", "--search", "ada"],
            {
                "candidates": [
                    {"user_id": "7", "username": "Ada"},
                    {"user_id": "8", "username": "adam"},
                ]
            },
            "7\tAda\n8\tadam\n",
        ),
        (
            ["user", "resolve", "73", "--username", "ada"],
            {"candidate": {"user_id": "7", "username": "Ada"}},
            "7\tAda\n",
        ),
        (
            ["team", "get-by-route", "/research/solvers"],
            {
                "team": {
                    "team_id": "11",
                    "group_id": "73",
                    "name": "Solvers",
                    "display_route": "research / Solvers",
                    "route": "/research/solvers",
                }
            },
            "11\t/research/solvers\tSolvers\n",
        ),
    ],
)
def test_read_only_lookup(
    requests: list[dict[str, object]], args: list[str], data: dict[str, object], text: str
) -> None:
    result = runner.invoke(cli.app, args)
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "schema_version": "dicehub.cli/v1",
        "ok": True,
        "data": data,
        "error": None,
    }
    plain = runner.invoke(cli.app, [*args, "--output", "text"])
    assert plain.exit_code == 0
    assert plain.stdout == text
    assert len(requests) == 2
    expected = (
        {"route": "/research/solvers"}
        if args[0] == "team"
        else {"namespaceId": "73", "searchFilter": "ada"}
    )
    assert all(call["variables"] == expected for call in requests)


@pytest.mark.parametrize("scope", ["group", "project", "app"])
def test_exact_role_preserves_roles_array_and_rejects_case_mismatch(
    requests: list[dict[str, object]], scope: str
) -> None:
    args = [scope, "roles", "73"]
    result = runner.invoke(cli.app, [*args, "--name", "EDITOR"])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["data"] == {"roles": [{"role_id": "4", "name": "EDITOR"}]}
    all_roles = runner.invoke(cli.app, args)
    assert len(json.loads(all_roles.stdout)["data"]["roles"]) == 2
    missing = runner.invoke(cli.app, [*args, "--name", "editor"])
    assert missing.exit_code == 4
    assert json.loads(missing.stdout)["error"]["reason"] == "NOT_FOUND"
    assert len(requests) == 3
    assert all(call["variables"] == {scope + "Id": "73"} for call in requests)


def test_user_search_rejects_email_locally(requests: list[dict[str, object]]) -> None:
    result = runner.invoke(cli.app, ["user", "search", "73", "--search", "ada@example.test"])
    assert result.exit_code == 2
    assert json.loads(result.stdout)["error"]["code"] == "CONFIGURATION_ERROR"
    assert "ada@example.test" not in result.output
    assert not requests
