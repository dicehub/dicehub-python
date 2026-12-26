"""Read-only membership lookups."""

from __future__ import annotations

from typing import Annotated

import typer

from dicehub.cli._runtime import run_with_client
from dicehub.cli.output import CLI_SCHEMA_VERSION, OutputFormat, terminal_safe, write_json
from dicehub.client import Client
from dicehub.users.models import MembershipCandidate

user_app = typer.Typer(
    name="user", add_completion=False, no_args_is_help=True, rich_markup_mode=None
)
team_app = typer.Typer(
    name="team", add_completion=False, no_args_is_help=True, rich_markup_mode=None
)

_NAMESPACE = typer.Argument(help="Target group, project, or app ID.")
_OUTPUT_OPTION = typer.Option("--output", case_sensitive=False, help="Output format.")


def _write_success(data: dict[str, object]) -> None:
    write_json({"schema_version": CLI_SCHEMA_VERSION, "ok": True, "data": data, "error": None})


def _write_candidate(candidate: MembershipCandidate) -> None:
    typer.echo(f"{terminal_safe(candidate.user_id)}\t{terminal_safe(candidate.username)}")


@user_app.command("search")
def search_users(
    namespace_id: Annotated[str, _NAMESPACE],
    search_filter: Annotated[
        str, typer.Option("--search", help="Username or name. Use 3 to 254 characters.")
    ],
    output: Annotated[OutputFormat, _OUTPUT_OPTION] = OutputFormat.JSON,
) -> None:
    """Find up to ten users eligible for membership in this namespace."""
    candidates = run_with_client(
        lambda client: client.users.search_membership_candidates(
            namespace_id=namespace_id, search_filter=search_filter
        ),
        output,
        client_type=Client,
    )
    if output is OutputFormat.JSON:
        _write_success({"candidates": [item.model_dump(mode="json") for item in candidates]})
    else:
        for candidate in candidates:
            _write_candidate(candidate)


@user_app.command("resolve")
def resolve_user(
    namespace_id: Annotated[str, _NAMESPACE],
    username: Annotated[str, typer.Option("--username", help="Exact username, ignoring case.")],
    output: Annotated[OutputFormat, _OUTPUT_OPTION] = OutputFormat.JSON,
) -> None:
    """Find one eligible user by exact username."""
    candidate = run_with_client(
        lambda client: client.users.resolve_membership_candidate(
            namespace_id=namespace_id, username=username
        ),
        output,
        client_type=Client,
    )
    if output is OutputFormat.JSON:
        _write_success({"candidate": candidate.model_dump(mode="json")})
    else:
        _write_candidate(candidate)


@team_app.command("get-by-route")
def get_team_by_route(
    route: Annotated[str, typer.Argument(help="Exact team route.")],
    output: Annotated[OutputFormat, _OUTPUT_OPTION] = OutputFormat.JSON,
) -> None:
    """Get one visible team by its canonical route."""
    team = run_with_client(
        lambda client: client.teams.get_by_route(route=route),
        output,
        client_type=Client,
    )
    if output is OutputFormat.JSON:
        _write_success({"team": team.model_dump(mode="json")})
    else:
        typer.echo(
            "\t".join(terminal_safe(value) for value in (team.team_id, team.route, team.name))
        )
