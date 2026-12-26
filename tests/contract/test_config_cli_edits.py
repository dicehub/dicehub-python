from __future__ import annotations

import json
import os
from functools import partial
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest
from typer.testing import CliRunner

from dicehub import Client
from dicehub.cli.app import app
from dicehub.cli.commands import config as commands

runner = CliRunner()
_SET = ["config", "content", "set-values", "--config-id", "42", "--path", "control.yaml", "--file"]
_IMPORT = ["config", "import-geometry", "--config-id", "42", "--filename"]
_CONVERSION_ID = "12345678-1234-5678-9234-567812345678"
_SETUP_ID = "87654321-4321-6789-9234-567812345678"


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body)
        status = {"succeeded": True, "error": None}
        result: dict[str, object]
        if body["operationName"] == "SetConfigValues":
            result = {"setConfigValues": {"status": status}}
        else:
            run: dict[str, object] = {
                "runId": _CONVERSION_ID,
                "state": "PREPARING",
                "executionStatus": None,
                "error": None,
                "flags": [],
                "updatedAt": "2026-08-13T10:11:12Z",
            }
            first = body["variables"]["filename"] == "cube.stl"
            result = {
                "importConfigGeometry": {
                    "status": status,
                    "conversionRun": run,
                    "setupRun": {**run, "runId": _SETUP_ID, "state": "IDLE"} if first else None,
                }
            }
        return httpx.Response(200, json={"data": {"configs": result}})

    monkeypatch.setenv("DICEHUB_API_KEY", uuid4().hex)
    monkeypatch.setenv("DICEHUB_URL", "https://dicehub.test")
    monkeypatch.delenv("DICEHUB_SESSION_COOKIE", raising=False)
    monkeypatch.setattr(commands, "Client", partial(Client, transport=httpx.MockTransport(handle)))
    return calls


@pytest.mark.parametrize("stdin", [False, True])
def test_set_values_sends_one_typed_batch(
    requests: list[dict[str, Any]], tmp_path: Path, stdin: bool
) -> None:
    updates = [
        {"path": ["controlDict", "endTime"], "value": 2**70},
        {"path": ["key/with/slashes"], "value": None},
        {"path": ["label"], "value": "private input"},
        {"path": ["enabled"], "value": True},
    ]
    data = json.dumps(updates)
    source = tmp_path / "updates.json"
    if not stdin:
        source.write_text(data, encoding="utf-8")
    result = runner.invoke(
        app, [*_SET, "-" if stdin else str(source)], input=data if stdin else None
    )

    assert result.exit_code == 0
    assert result.stderr == ""
    assert json.loads(result.stdout) == {
        "schema_version": "dicehub.cli/v1",
        "ok": True,
        "data": {"config_id": "42", "path": "control.yaml", "updated": True},
        "error": None,
    }
    assert len(requests) == 1
    assert requests[0]["operationName"] == "SetConfigValues"
    assert requests[0]["variables"] == {
        "configId": "42",
        "path": "control.yaml",
        "updates": updates,
    }


@pytest.mark.parametrize(
    "source",
    [
        b"\xff",
        b'[{"path":["key"],"value":"private input","value":2}]',
        b'[{"path":["key"],"value":"private input"},{"path":["key"],"value":2}]',
        b'[{"path":["key"],"value":{"nested":"private input"}}]',
        b'[{"path":["key"],"value":1e400}]',
        b'[{"path":"private input","value":false}]',
        b'[{"path":["key"],"value":true}]' + b" " * (2 * 1024 * 1024),
    ],
)
def test_invalid_updates_are_private_and_send_nothing(
    requests: list[dict[str, Any]], source: bytes
) -> None:
    result = runner.invoke(app, [*_SET, "-"], input=source)
    assert result.exit_code == 2
    assert json.loads(result.stdout)["error"]["code"] == "CONFIGURATION_ERROR"
    assert "private input" not in result.stdout + result.stderr
    assert not requests


def test_special_sources_are_rejected_without_opening_them(
    requests: list[dict[str, Any]], tmp_path: Path
) -> None:
    source = tmp_path / "updates.json"
    source.write_text('[{"path":["key"],"value":true}]', encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(source)
    sources = [tmp_path, link, tmp_path / "missing"]
    if hasattr(os, "mkfifo"):
        fifo = tmp_path / "fifo"
        os.mkfifo(fifo)
        sources.append(fifo)
    for path in sources:
        result = runner.invoke(app, [*_SET, str(path)])
        assert result.exit_code == 2
        assert str(tmp_path) not in result.stdout + result.stderr
    assert not requests


def test_geometry_import_needs_confirmation_before_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DICEHUB_API_KEY", raising=False)
    monkeypatch.delenv("DICEHUB_SESSION_COOKIE", raising=False)
    result = runner.invoke(app, [*_IMPORT, "cube.stl"])
    assert result.exit_code == 2
    assert "--yes" in json.loads(result.stdout)["error"]["message"]


@pytest.mark.parametrize("filename", ["cube.stl", "second.stl"])
def test_geometry_import_returns_ordered_snapshots(
    requests: list[dict[str, Any]], filename: str
) -> None:
    result = runner.invoke(app, [*_IMPORT, filename, "--yes"])
    assert result.exit_code == 0
    assert len(requests) == 1
    assert requests[0]["operationName"] == "ImportConfigGeometry"
    assert requests[0]["variables"] == {"configId": "42", "filename": filename}
    payload = json.loads(result.stdout)
    assert payload["schema_version"] == "dicehub.cli/v1"
    assert payload["data"]["conversion_run"]["run_id"] == _CONVERSION_ID
    if filename == "cube.stl":
        assert payload["data"]["setup_run"]["run_id"] == _SETUP_ID
    else:
        assert payload["data"]["setup_run"] is None
