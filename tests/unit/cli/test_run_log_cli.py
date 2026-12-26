from __future__ import annotations

import json
import secrets
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from dicehub import ProtocolError, RunLogContent, RunLogEntry, RunLogPage, SortOrder
from dicehub.cli.app import app
from dicehub.cli.commands import run as run_commands

RUN = "12345678-1234-5678-abcd-567812345678"
PATH = "solver/log.runner"
CONTENT = "private β\r\n\x1b[31m\u202e"
runner = CliRunner()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    monkeypatch.delenv("DICEHUB_API_KEY", raising=False)
    monkeypatch.delenv("DICEHUB_SESSION_COOKIE", raising=False)
    monkeypatch.delenv("DICEHUB_URL", raising=False)
    factory = MagicMock()
    factory.return_value.__enter__.return_value = SimpleNamespace(runs=factory.runs)
    monkeypatch.setattr(run_commands, "Client", factory)
    return factory


@pytest.mark.parametrize("search", ["--search", "--search-filter"])
def test_list_logs_uses_session_and_preserves_filters(
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
    search: str,
) -> None:
    session = secrets.token_urlsafe()
    monkeypatch.setenv("DICEHUB_SESSION_COOKIE", session)
    client.runs.list_logs.return_value = RunLogPage(
        logs=(RunLogEntry(run_id=RUN, path=PATH),), offset=2, count=3, cursor="last"
    )
    result = runner.invoke(
        app,
        [
            "run",
            "logs",
            "list",
            RUN,
            search,
            "solver",
            "--limit",
            "2",
            "--offset",
            "2",
            "--order",
            "desc",
            "--cursor",
            "next",
        ],
    )
    assert result.exit_code == 0 and not result.stderr
    assert session not in result.stdout
    client.assert_called_once_with(base_url="http://127.0.0.1:8080", session_cookie=session)
    client.runs.list_logs.assert_called_once_with(
        run_id=RUN, order=SortOrder.DESC, limit=2, offset=2, search_filter="solver", cursor="next"
    )
    assert json.loads(result.stdout)["data"] == {
        "logs": [{"run_id": RUN, "path": PATH}],
        "page": {"offset": 2, "count": 3, "cursor": "last"},
    }


def test_get_preserves_decoded_json_and_escapes_text(
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = secrets.token_urlsafe()
    monkeypatch.setenv("DICEHUB_SESSION_COOKIE", session)
    monkeypatch.setenv("DICEHUB_URL", "https://dicehub.test")
    log = RunLogContent(
        run_id=RUN, namespace_id="42", path=PATH, bytes=len(CONTENT.encode()), content=CONTENT
    )
    client.runs.get_log.return_value = log
    arguments = ["run", "logs", "get", RUN, "--path", PATH, "--max-bytes", "64"]
    result = runner.invoke(app, arguments)
    assert result.exit_code == 0 and not result.stderr
    assert session not in result.stdout and "\x1b" not in result.stdout
    assert json.loads(result.stdout) == {
        "schema_version": "dicehub.cli/v1",
        "ok": True,
        "data": {"log": log.model_dump()},
        "error": None,
    }
    client.assert_called_once_with(base_url="https://dicehub.test", session_cookie=session)
    client.runs.get_log.assert_called_once_with(run_id=RUN, path=PATH, max_bytes=64)
    text = runner.invoke(app, [*arguments, "--output", "text"])
    assert text.exit_code == 0
    assert text.stdout == "private β\n\\x1b[31m\\u202e\n"
    client.runs.get_log.side_effect = ProtocolError("Invalid run log.")
    failed = runner.invoke(app, arguments)
    assert failed.exit_code != 0 and "private" not in failed.output
    assert json.loads(failed.stdout)["data"] is None


def test_get_masks_secrets_unless_raw(client: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
    session = secrets.token_urlsafe()
    monkeypatch.setenv("DICEHUB_SESSION_COOKIE", session)
    content = f"Time = 1\nx={session}\nEnd\n"
    client.runs.get_log.return_value = RunLogContent(
        run_id=RUN, namespace_id="42", path=PATH, bytes=len(content), content=content
    )
    arguments = ["run", "logs", "get", RUN, "--path", PATH]
    log = json.loads(runner.invoke(app, arguments).stdout)["data"]["log"]
    assert log["content"] == "Time = 1\n[redacted]\nEnd\n" and log["bytes"] == len(content)
    text = runner.invoke(app, [*arguments, "--output", "text"])
    assert text.stdout == "Time = 1\n[redacted]\nEnd\n"
    raw = runner.invoke(app, [*arguments, "--raw"])
    assert json.loads(raw.stdout)["data"]["log"]["content"] == content


@pytest.mark.parametrize("args", [["list", RUN], ["get", RUN, "--path", PATH]])
@pytest.mark.parametrize("mode", ["missing", "key", "both"])
def test_logs_reject_invalid_credential_modes_before_client_creation(
    client: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
    args: list[str],
    mode: str,
) -> None:
    key, session = secrets.token_urlsafe(), secrets.token_urlsafe()
    if mode != "missing":
        monkeypatch.setenv("DICEHUB_API_KEY", key)
    if mode == "both":
        monkeypatch.setenv("DICEHUB_SESSION_COOKIE", session)
    result = runner.invoke(app, ["run", "logs", *args])
    assert result.exit_code == (2 if mode == "both" else 3)
    assert key not in result.output and session not in result.output
    assert json.loads(result.stdout)["data"] is None
    client.assert_not_called()
