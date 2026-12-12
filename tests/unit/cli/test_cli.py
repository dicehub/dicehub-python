from __future__ import annotations

import json
from secrets import token_urlsafe
from typing import Any
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner, Result

from dicehub import AuthContext, AuthenticationError, IdentityMode, User
from dicehub.cli.app import app
from dicehub.cli.commands import auth as auth_commands

runner = CliRunner()
_KEY = token_urlsafe()
_COOKIE = token_urlsafe()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    for name in ("DICEHUB_API_KEY", "DICEHUB_SESSION_COOKIE", "DICEHUB_URL"):
        monkeypatch.delenv(name, raising=False)
    constructor = MagicMock()
    monkeypatch.setattr(auth_commands, "Client", constructor)
    return constructor


def _output(result: Result, expected_exit: int) -> dict[str, Any]:
    assert result.exit_code == expected_exit
    assert result.stderr == "" and result.stdout.count("\n") == 1
    combined = result.stdout
    error = result.exception
    while error is not None:
        combined += repr(error)
        error = error.__cause__ or error.__context__
    assert _KEY not in combined and _COOKIE not in combined and "private-value" not in combined
    payload: dict[str, Any] = json.loads(result.stdout)
    assert payload["schema_version"] == "dicehub.cli/v1"
    assert payload["ok"] is (expected_exit == 0)
    return payload


def test_whoami_uses_explicit_origin(client: MagicMock) -> None:
    client.return_value.__enter__.return_value.users.me.return_value = User(
        user_id="42", username="ros"
    )
    result = runner.invoke(
        app,
        ["auth", "whoami", "--output", "json"],
        env={"DICEHUB_SESSION_COOKIE": _COOKIE, "DICEHUB_URL": "https://dicehub.test"},
    )
    client.assert_called_once_with(base_url="https://dicehub.test", session_cookie=_COOKIE)
    payload = _output(result, 0)
    assert payload["data"] == {"user_id": "42", "username": "ros"}
    assert payload["error"] is None


def test_status_uses_hosted_origin(client: MagicMock) -> None:
    client.return_value.__enter__.return_value.auth.context.return_value = AuthContext(
        identity_mode=IdentityMode.API_KEY
    )
    result = runner.invoke(app, ["auth", "status"], env={"DICEHUB_API_KEY": _KEY})
    client.assert_called_once_with(base_url="https://dicehub.com", api_key=_KEY)
    assert _output(result, 0)["data"] == {"identity_mode": "API_KEY"}


def test_text_output_escapes_terminal_controls(client: MagicMock) -> None:
    client.return_value.__enter__.return_value.users.me.return_value = User(
        user_id="42\n", username="ros\x1b]8;;spoof\x07"
    )
    result = runner.invoke(
        app, ["auth", "whoami", "--output", "text"], env={"DICEHUB_SESSION_COOKIE": _COOKIE}
    )
    assert result.exit_code == 0
    assert result.stdout == r"ros\x1b]8;;spoof\x07 (42\n)" + "\n"


@pytest.mark.parametrize(
    ("command", "env", "missing"),
    [
        ("whoami", {"DICEHUB_API_KEY": _KEY}, "DICEHUB_SESSION_COOKIE"),
        ("status", {"DICEHUB_SESSION_COOKIE": _COOKIE}, "DICEHUB_API_KEY"),
        ("whoami", {"DICEHUB_API_KEY": _KEY, "DICEHUB_SESSION_COOKIE": _COOKIE}, None),
        ("status", {"DICEHUB_API_KEY": _KEY, "DICEHUB_SESSION_COOKIE": _COOKIE}, None),
        ("status", {"DICEHUB_API_KEY": "", "DICEHUB_SESSION_COOKIE": _COOKIE}, None),
    ],
)
def test_requires_exact_credential(
    client: MagicMock, command: str, env: dict[str, str], missing: str | None
) -> None:
    result = runner.invoke(app, ["auth", command], env=env)
    client.assert_not_called()
    assert _output(result, 3 if missing else 2)["error"] == {
        "code": "AUTH_REQUIRED" if missing else "CONFIGURATION_ERROR",
        "message": f"{missing} is required."
        if missing
        else "DICEHUB_API_KEY and DICEHUB_SESSION_COOKIE are mutually exclusive.",
        "retryable": False,
    }


@pytest.mark.parametrize("command", ["whoami", "status"])
@pytest.mark.parametrize("unexpected", [False, True])
def test_auth_failure_is_structured_and_redacted(
    client: MagicMock, command: str, unexpected: bool
) -> None:
    services = client.return_value.__enter__.return_value
    if command == "whoami":
        call = services.users.me
        env = {"DICEHUB_SESSION_COOKIE": _COOKIE}
    else:
        call = services.auth.context
        env = {"DICEHUB_API_KEY": _KEY}
    call.side_effect = (
        RuntimeError(_KEY + _COOKIE)
        if unexpected
        else AuthenticationError("dicehub authentication failed.")
    )
    result = runner.invoke(app, ["auth", command], env=env)
    call.assert_called_once_with()
    error = _output(result, 1 if unexpected else 3)["error"]
    assert error["code"] == ("DICEHUB_ERROR" if unexpected else "AUTH_FAILED")


@pytest.mark.parametrize(
    ("command", "option"),
    [("status", "--api-key"), ("whoami", "--session-cookie"), ("status", "--url")],
)
def test_rejects_sensitive_options(client: MagicMock, command: str, option: str) -> None:
    env = {"DICEHUB_SESSION_COOKIE": _COOKIE} if command == "whoami" else {"DICEHUB_API_KEY": _KEY}
    result = runner.invoke(
        app, ["auth", command, option, "private-value", "--output", "json"], env=env
    )
    client.assert_not_called()
    assert _output(result, 2)["error"]["code"] == "USAGE_ERROR"
