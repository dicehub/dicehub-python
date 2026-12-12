"""Study commands for templates that run several stages."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, TypeVar

import typer

from dicehub.cli._runtime import fail, run_with_client
from dicehub.cli.output import CLI_SCHEMA_VERSION, OutputFormat, terminal_safe, write_json
from dicehub.client import Client
from dicehub.errors import ConfigurationError
from dicehub.studies.models import Study

study_app = typer.Typer(
    name="study", add_completion=False, no_args_is_help=True, rich_markup_mode=None
)
_Result = TypeVar("_Result")
_ConfigId = Annotated[str, typer.Option("--config-id", help="Exact configuration ID.")]
_StudyId = Annotated[str, typer.Argument(help="Exact study UUID.")]
_Output = Annotated[
    OutputFormat, typer.Option("--output", case_sensitive=False, help="Output format.")
]


def _run(action: Callable[[Client], _Result], output: OutputFormat) -> _Result:
    return run_with_client(action, output, client_type=Client)


def _success(data: dict[str, object]) -> None:
    write_json({"schema_version": CLI_SCHEMA_VERSION, "ok": True, "data": data, "error": None})


def _write(study: Study, output: OutputFormat) -> None:
    if output is OutputFormat.JSON:
        _success({"study": study.model_dump(mode="json")})
    else:
        typer.echo(
            "\t".join(
                terminal_safe(value)
                for value in (study.study_id, study.state, study.updated_at.isoformat())
            )
        )


@study_app.command("start")
def start_study(
    config_id: _ConfigId,
    stages: Annotated[list[str], typer.Option("--stage", help="Repeat in execution order.")],
    machine_type_id: Annotated[
        str, typer.Option("--machine-type-id", "--machine-type", help="Exact machine type ID.")
    ],
    node_count: Annotated[
        int, typer.Option("--node-count", "--nodes", min=1, help="Nodes per stage run.")
    ] = 1,
    cpu_count: Annotated[
        int | None, typer.Option("--cpu-count", "--cpus", min=1, help="CPUs per node.")
    ] = None,
    configuration: Annotated[
        str, typer.Option("--configuration", help="Study layout, 1 or 2.")
    ] = "1",
    wind_directions: Annotated[
        list[int] | None,
        typer.Option("--wind-direction", min=0, max=359, help="Repeat for each PWC direction."),
    ] = None,
    source_study_id: Annotated[
        str | None,
        typer.Option("--source-study-id", help="Source study UUID in this configuration."),
    ] = None,
    yes: Annotated[
        bool,
        typer.Option("--yes", "--force", "-f", help="Confirm use of paid compute and storage."),
    ] = False,
    output: _Output = OutputFormat.JSON,
) -> None:
    """Start a study. A study can create several paid runs."""
    if not yes:
        fail(ConfigurationError("Study start requires --yes or --force."), output)
    study = _run(
        lambda client: client.studies.start(
            config_id=config_id,
            stages=stages,
            machine_type_id=machine_type_id,
            node_count=node_count,
            cpu_count=cpu_count,
            configuration=configuration,
            wind_directions=wind_directions or (),
            source_study_id=source_study_id,
        ),
        output,
    )
    _write(study, output)


@study_app.command("list")
def list_studies(
    config_id: _ConfigId,
    limit: Annotated[int, typer.Option("--limit", min=1, max=50, help="Page size.")] = 20,
    offset: Annotated[int, typer.Option("--offset", min=0, max=2**31 - 1, help="Page offset.")] = 0,
    output: _Output = OutputFormat.JSON,
) -> None:
    """List one page of studies for a configuration, newest first."""
    page = _run(
        lambda client: client.studies.list(config_id=config_id, limit=limit, offset=offset),
        output,
    )
    if output is OutputFormat.JSON:
        _success(
            {
                "studies": [item.model_dump(mode="json") for item in page.studies],
                "page": {"limit": page.limit, "offset": page.offset, "has_more": page.has_more},
            }
        )
    else:
        for item in page.studies:
            _write(item, output)


@study_app.command("get")
def get_study(
    study_id: _StudyId, config_id: _ConfigId, output: _Output = OutputFormat.JSON
) -> None:
    """Get a study and its stage runs."""
    study = _run(lambda client: client.studies.get(config_id=config_id, study_id=study_id), output)
    _write(study, output)


@study_app.command("status")
def study_status(
    study_id: _StudyId, config_id: _ConfigId, output: _Output = OutputFormat.JSON
) -> None:
    """Read the current study state without polling."""
    study = _run(
        lambda client: client.studies.status(config_id=config_id, study_id=study_id), output
    )
    _write(study, output)


@study_app.command("wait")
def wait_study(
    study_id: _StudyId,
    config_id: _ConfigId,
    timeout: Annotated[float, typer.Option("--timeout", help="Maximum wait in seconds.")],
    interval: Annotated[
        float, typer.Option("--interval", "--poll", help="Seconds between checks.")
    ] = 2,
    output: _Output = OutputFormat.JSON,
) -> None:
    """Wait for a terminal study state. A timeout leaves the study running."""
    study = _run(
        lambda client: client.studies.wait(
            config_id=config_id, study_id=study_id, timeout=timeout, interval=interval
        ),
        output,
    )
    _write(study, output)


@study_app.command("stop")
def stop_study(
    study_id: _StudyId,
    config_id: _ConfigId,
    yes: Annotated[
        bool, typer.Option("--yes", "--force", "-f", help="Confirm the stop request.")
    ] = False,
    output: _Output = OutputFormat.JSON,
) -> None:
    """Request a stop. Check status to confirm completion."""
    if not yes:
        fail(ConfigurationError("Study stop requires --yes or --force."), output)
    _run(lambda client: client.studies.stop(config_id=config_id, study_id=study_id), output)
    if output is OutputFormat.JSON:
        _success({"study_id": study_id, "config_id": config_id, "stop_requested": True})
    else:
        typer.echo(f"Stop requested for study {terminal_safe(study_id)}.")
