"""Use the real CLI registration once. Each invocation still gets a fresh context."""

from __future__ import annotations

import pytest
import typer
import typer.testing
from typer._click.core import Command
from typer.main import get_command

from dicehub.cli.app import app


@pytest.fixture(scope="session")
def registered_cli() -> Command:
    return get_command(app)


@pytest.fixture(autouse=True)
def reuse_registration(monkeypatch: pytest.MonkeyPatch, registered_cli: Command) -> None:
    # Typer's test runner rebuilds every command for each invoke. Only share the
    # fixed dicehub tree. Tests that construct a local parser get a new tree.
    def command_for(application: typer.Typer) -> Command:
        return registered_cli if application is app else get_command(application)

    monkeypatch.setattr(typer.testing, "_get_command", command_for)
