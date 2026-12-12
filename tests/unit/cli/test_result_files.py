from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from typer.testing import CliRunner

from dicehub.cli.app import app
from dicehub.cli.commands import config, resource
from dicehub.resources import Resource, ResourcePage, ResourceType
from dicehub.storage import DownloadReceipt

runner = CliRunner()
RUN = "12345678-1234-5678-9234-567812345678"
FILE = "12345678-1234-5678-9234-567812345679"
ROOT = f"run/{RUN}/result"
KEY = f"data/{ROOT}/dir/output.csv"


def _entry(
    key: str = KEY,
    namespace: str = "42",
    uid: str = FILE,
    kind: ResourceType = ResourceType.FILE,
) -> Resource:
    return Resource(resource_id=uid, namespace_id=namespace, key=key, resource_type=kind)


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    monkeypatch.delenv("DICEHUB_SESSION_COOKIE", raising=False)
    monkeypatch.setenv("DICEHUB_API_KEY", uuid4().hex)
    constructor = MagicMock()
    monkeypatch.setattr(resource, "Client", constructor)
    monkeypatch.setattr(config, "Client", constructor)
    fake: MagicMock = constructor.return_value.__enter__.return_value
    fake.runs.get.return_value.run_id = RUN
    fake.runs.get.return_value.namespace_id = "42"
    fake.resources.get.return_value = _entry()
    return fake


def test_result_listing_uses_run_namespace_and_relative_paths(client: MagicMock) -> None:
    client.resources.list.return_value = ResourcePage(
        resources=(_entry(),), offset=1, count=2, cursor="next"
    )
    result = runner.invoke(app, ["files", "ls", "--run-id", RUN, "--offset", "1", "--limit", "3"])
    assert result.exit_code == 0, result.stdout
    client.runs.get.assert_called_once_with(run_id=RUN)
    client.resources.list.assert_called_once_with(
        namespace_id="42", path=ROOT, recursive=True, offset=1, limit=3, cursor=None
    )
    assert json.loads(result.stdout)["data"] == {
        "files": [
            {
                "file_id": FILE,
                "path": "dir/output.csv",
                "namespace_id": "42",
                "resource_type": "FILE",
            }
        ],
        "page": {"offset": 1, "count": 2, "cursor": "next"},
    }


@pytest.mark.parametrize(
    "entries",
    [
        (_entry(namespace="43"),),
        (_entry(KEY.replace("result/", "result2/")),),
        (_entry(), _entry(KEY + "2")),
        (_entry(), _entry(uid=RUN)),
    ],
)
def test_bad_listing_never_returns_partial_data(
    client: MagicMock, entries: tuple[Resource, ...]
) -> None:
    client.resources.list.return_value = ResourcePage(
        resources=entries, offset=0, count=2, cursor=""
    )
    result = runner.invoke(app, ["file", "list", "--run-id", RUN])
    assert result.exit_code != 0
    assert json.loads(result.stdout)["data"] is None
    assert "output.csv" not in result.stdout


def test_different_run_rejected_before_listing(client: MagicMock) -> None:
    client.runs.get.return_value.run_id = FILE
    result = runner.invoke(app, ["file", "list", "--run-id", RUN])
    assert result.exit_code != 0
    client.resources.list.assert_not_called()


def test_download_uses_stripped_key_and_user_destination(client: MagicMock) -> None:
    client.storage.download_file.return_value = DownloadReceipt(
        path=KEY[5:], namespace_id="42", bytes_received=15, sha256="0" * 64
    )
    result = runner.invoke(app, ["files", "download", FILE, "--destination", "./chosen"])
    assert result.exit_code == 0
    client.storage.download_file.assert_called_once_with(
        namespace_id="42",
        path=KEY[5:],
        destination_path=Path("chosen"),
        overwrite=False,
        max_bytes=256 * 1024 * 1024,
    )
    assert json.loads(result.stdout)["data"]["download"]["bytes_received"] == 15


@pytest.mark.parametrize(
    "entry",
    [
        _entry(uid=RUN),
        _entry("data"),
        _entry(kind=ResourceType.FOLDER),
        _entry(kind=ResourceType.CHANNEL),
    ],
)
def test_unexpected_lookup_cannot_start_transfer(client: MagicMock, entry: Resource) -> None:
    client.resources.get.return_value = entry
    result = runner.invoke(app, ["file", "download", FILE, "--destination", "chosen"])
    assert result.exit_code != 0
    client.storage.download_file.assert_not_called()


def test_resource_text_and_lookup(client: MagicMock, tmp_path: Path) -> None:
    source = tmp_path / "input.txt"
    source.write_bytes("private π".encode())
    result = runner.invoke(
        app,
        [
            "resources",
            "create-text",
            "--namespace-id",
            "42",
            "--path",
            "a.txt",
            "--file",
            str(source),
            "--force",
        ],
    )
    assert result.exit_code == 0 and "private" not in result.stdout
    client.resources.create_text.assert_called_once_with(
        namespace_id="42", path="a.txt", content="private π"
    )
    result = runner.invoke(
        app, ["resource", "set-text", FILE, "--file", "-", "--yes"], input="private\n"
    )
    assert result.exit_code == 0 and "private" not in result.stdout
    client.resources.set_text.assert_called_once_with(resource_id=FILE, content="private\n")
    client.resources.get_text.return_value = "ok\x1b\n"
    result = runner.invoke(app, ["resource", "get-text", FILE, "--output", "text"])
    assert result.exit_code == 0 and result.stdout == "ok\\x1b\\n\n"
    client.resources.get_by_key.return_value = _entry()
    result = runner.invoke(app, ["resource", "get-by-key", "42", KEY[5:]])
    assert json.loads(result.stdout)["data"]["resource"]["resource_id"] == FILE


@pytest.mark.parametrize("data", [b"\xff", b"x" * (2 * 1024 * 1024 + 1)])
def test_bad_text_is_rejected(client: MagicMock, data: bytes) -> None:
    result = runner.invoke(app, ["resource", "set-text", FILE, "--file", "-", "--yes"], input=data)
    assert result.exit_code != 0
    assert json.loads(result.stdout)["error"]["code"] == "CONFIGURATION_ERROR"
    client.resources.set_text.assert_not_called()


def test_require_confirmation_and_explicit_session(
    client: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = runner.invoke(app, ["resource", "set-text", FILE, "--file", "-"])
    assert result.exit_code != 0
    client.resources.set_text.assert_not_called()
    command = ["config", "set-default", "42"]
    assert runner.invoke(app, [*command, "--yes"]).exit_code != 0
    monkeypatch.delenv("DICEHUB_API_KEY")
    monkeypatch.setenv("DICEHUB_SESSION_COOKIE", uuid4().hex)
    assert runner.invoke(app, command).exit_code != 0
    client.configs.set_default.assert_not_called()
    result = runner.invoke(app, [*command, "--force"])
    assert result.exit_code == 0
    client.configs.set_default.assert_called_once_with(config_id="42")
