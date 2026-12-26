"""Reuse dicehub's command definitions in CLI unit and contract tests."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from typer._click.core import Command


@pytest.fixture(scope="session")
def registered_cli() -> Command:
    from typer.main import get_command

    from dicehub.cli.app import app

    return get_command(app)


@pytest.fixture(scope="module", autouse=True)
def reuse_registration(request: pytest.FixtureRequest) -> Iterator[None]:
    # Only CLI modules need Typer. Build the tree before function-scoped mocks run.
    if request.path.parent.name != "cli" and "cli" not in request.path.stem.split("_"):
        yield
        return

    import typer.testing
    from typer.main import get_command

    from dicehub.cli.app import app

    registered: Command = request.getfixturevalue("registered_cli")

    def command_for(application: typer.Typer) -> Command:
        # Keep a fresh context per invocation and rebuild local parser apps.
        return registered if application is app else get_command(application)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(typer.testing, "_get_command", command_for)
        yield
