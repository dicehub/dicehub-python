"""Individual result file operations composed from public SDK services."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, TypedDict

import typer

from dicehub.cli.commands.resource import (
    _OUTPUT_OPTION,
    _model_data,
    _run,
    _write_receipt_text,
    _write_success,
)
from dicehub.cli.output import OutputFormat, terminal_safe
from dicehub.client import Client
from dicehub.errors import ConfigurationError, ProtocolError
from dicehub.resources._validation import MAX_STORAGE_BYTES
from dicehub.resources.models import ResourcePage, ResourceType
from dicehub.storage.models import DownloadReceipt

file_app = typer.Typer(
    name="file", add_completion=False, no_args_is_help=True, rich_markup_mode=None
)


class _Entry(TypedDict):
    file_id: str
    namespace_id: str
    path: str
    resource_type: str


def _list_files(
    client: Client, run_id: str, offset: int, limit: int, cursor: str | None
) -> tuple[list[_Entry], ResourcePage]:
    run = client.runs.get(run_id=run_id)
    if run.run_id != run_id.lower():
        raise ProtocolError("dicehub returned a different run.")
    path = f"run/{run.run_id}/result"
    page = client.resources.list(
        namespace_id=run.namespace_id,
        path=path,
        recursive=True,
        offset=offset,
        limit=limit,
        cursor=cursor,
    )
    if (
        page.offset != offset
        or len(page.resources) > limit
        or (page.resources and page.count < offset + len(page.resources))
    ):
        raise ProtocolError("dicehub returned an invalid result page.")
    prefix = f"data/{path}/"
    ids: set[str] = set()
    keys: set[str] = set()
    entries: list[_Entry] = []
    for resource in page.resources:
        if (
            resource.namespace_id != run.namespace_id
            or not resource.key.startswith(prefix)
            or resource.resource_id in ids
            or resource.key in keys
        ):
            raise ProtocolError("dicehub returned an invalid or duplicate result entry.")
        ids.add(resource.resource_id)
        keys.add(resource.key)
        entries.append(
            {
                "file_id": resource.resource_id,
                "namespace_id": resource.namespace_id,
                "path": resource.key.removeprefix(prefix),
                "resource_type": resource.resource_type.value,
            }
        )
    return entries, page


@file_app.command("list")
def list_files(
    run_id: Annotated[str, typer.Option("--run-id", help="Exact run UUID.")],
    offset: Annotated[int, typer.Option("--offset", min=0, help="Result offset.")] = 0,
    limit: Annotated[int, typer.Option("--limit", min=1, max=50, help="Page size.")] = 20,
    cursor: Annotated[str | None, typer.Option("--cursor", help="Pagination cursor.")] = None,
    output: Annotated[OutputFormat, _OUTPUT_OPTION] = OutputFormat.JSON,
) -> None:
    """List a page of entries under a run's result directory."""
    entries, page = _run(lambda client: _list_files(client, run_id, offset, limit, cursor), output)
    if output is OutputFormat.JSON:
        _write_success(
            {
                "files": entries,
                "page": {"offset": page.offset, "count": page.count, "cursor": page.cursor},
            }
        )
    else:
        for entry in entries:
            typer.echo("\t".join(terminal_safe(str(value)) for value in entry.values()))


@file_app.command("download")
def download_file(
    file_id: Annotated[str, typer.Argument(help="Exact file UUID.")],
    destination: Annotated[Path, typer.Option("--destination", help="New local file path.")],
    max_bytes: Annotated[
        int, typer.Option("--max-bytes", min=1, max=MAX_STORAGE_BYTES, help="Download byte limit.")
    ] = 256 * 1024 * 1024,
    output: Annotated[OutputFormat, _OUTPUT_OPTION] = OutputFormat.JSON,
) -> None:
    """Download a FILE or TEXT entry to a new file without overwriting."""

    def action(client: Client) -> DownloadReceipt:
        resource = client.resources.get(resource_id=file_id.lower())
        if resource.resource_id != file_id.lower() or not resource.key.startswith("data/"):
            raise ProtocolError("dicehub returned an invalid file reference.")
        if resource.resource_type not in (ResourceType.FILE, ResourceType.TEXT):
            raise ConfigurationError("Only FILE and TEXT entries can be downloaded.")
        return client.storage.download_file(
            namespace_id=resource.namespace_id,
            path=resource.key.removeprefix("data/"),
            destination_path=destination,
            overwrite=False,
            max_bytes=max_bytes,
        )

    receipt = _run(action, output)
    if output is OutputFormat.JSON:
        _write_success({"file_id": file_id.lower(), "download": _model_data(receipt)})
    else:
        _write_receipt_text(receipt, "bytes_received")
