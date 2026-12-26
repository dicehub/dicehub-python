from __future__ import annotations

import json
from secrets import token_urlsafe
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from dicehub import cli as cli_module
from dicehub.cli.commands import project as project_commands

runner = CliRunner()


def _exception_chain_text(error: BaseException | None) -> str:
    values: list[str] = []
    seen: set[int] = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        values.append(repr(error))
        error = error.__cause__ or error.__context__
    return " ".join(values)


_KEY = token_urlsafe()
_COOKIE = token_urlsafe()
_ORIGIN = {"DICEHUB_URL": "https://dicehub.test"}
_BOTH = {**_ORIGIN, "DICEHUB_API_KEY": _KEY, "DICEHUB_SESSION_COOKIE": _COOKIE}
_CONFLICT = "DICEHUB_API_KEY and DICEHUB_SESSION_COOKIE are mutually exclusive."
_SESSION_ONLY = "DICEHUB_SESSION_COOKIE is not supported for this command; use DICEHUB_API_KEY."


@pytest.mark.parametrize(
    ("arguments", "environment", "exit_code", "message"),
    [
        (["list"], _BOTH, 2, _CONFLICT),
        (["create", "--name", "Demo", "--slug", "demo"], _BOTH, 2, _CONFLICT),
        (["get", "41"], {"DICEHUB_API_KEY": "", "DICEHUB_SESSION_COOKIE": _COOKIE}, 2, _CONFLICT),
        (["list"], {**_ORIGIN, "DICEHUB_API_KEY": ""}, 3, "DICEHUB_API_KEY must not be empty."),
        (
            ["get", "41"],
            {"DICEHUB_SESSION_COOKIE": ""},
            3,
            "DICEHUB_SESSION_COOKIE must not be empty.",
        ),
        (["get", "41"], {**_ORIGIN, "DICEHUB_SESSION_COOKIE": _COOKIE}, 2, _SESSION_ONLY),
        (["get", "41"], _ORIGIN, 3, "DICEHUB_API_KEY is required."),
    ],
)
def test_project_credentials_fail_before_client_construction(
    monkeypatch: pytest.MonkeyPatch,
    arguments: list[str],
    environment: dict[str, str],
    exit_code: int,
    message: str,
) -> None:
    for name in _BOTH:
        monkeypatch.delenv(name, raising=False)
    constructor = Mock(side_effect=AssertionError("Unexpected client construction"))
    monkeypatch.setattr(project_commands, "Client", constructor)
    result = runner.invoke(cli_module.app, ["project", *arguments], env=environment)

    assert constructor.mock_calls == []
    assert result.exit_code == exit_code
    assert result.stderr == ""
    assert json.loads(result.stdout) == {
        "schema_version": "dicehub.cli/v1",
        "ok": False,
        "data": None,
        "error": {
            "code": "CONFIGURATION_ERROR" if exit_code == 2 else "AUTH_REQUIRED",
            "message": message,
            "retryable": False,
        },
    }
    combined = result.stdout + _exception_chain_text(result.exception)
    assert _KEY not in combined and _COOKIE not in combined
