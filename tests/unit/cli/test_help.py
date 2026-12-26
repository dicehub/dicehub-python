from __future__ import annotations

import os
import re
import shlex
from collections.abc import Iterator
from contextlib import ExitStack
from pathlib import Path
from typing import NoReturn

import httpx
import pytest
from typer._click.core import Command, Context
from typer.core import TyperGroup, TyperOption
from typer.main import get_command
from typer.testing import CliRunner

import dicehub
from dicehub.cli._examples import EXAMPLES
from dicehub.cli.app import app
from dicehub.client import Client

runner = CliRunner()


def _walk(
    command: Command, path: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], Command]]:
    yield path, command
    if isinstance(command, TyperGroup):
        for name, child in command.commands.items():
            yield from _walk(child, (*path, name))


_ENVIRONMENT_NAMES = ("DICEHUB_API_KEY", "DICEHUB_SESSION_COOKIE", "DICEHUB_URL")


@pytest.fixture(autouse=True)
def forbid_client_and_environment_reads(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    attempts: list[str] = []
    original_getitem = type(os.environ).__getitem__

    def guarded_getitem(environment: os._Environ[str], name: str) -> str:
        if name in _ENVIRONMENT_NAMES:
            attempts.append(name)
            raise AssertionError("Static CLI pages must not read credentials or the origin.")
        return original_getitem(environment, name)

    def forbidden_client(*args: object, **kwargs: object) -> NoReturn:
        attempts.append("client")
        raise AssertionError("Static CLI pages must not construct a client.")

    monkeypatch.setattr(type(os.environ), "__getitem__", guarded_getitem)
    monkeypatch.setattr(Client, "__init__", forbidden_client)
    monkeypatch.setattr(httpx.Client, "__init__", forbidden_client)
    yield
    assert attempts == []


def _help(path: tuple[str, ...], *, width: int = 80) -> str:
    result = runner.invoke(app, [*path, "--help"], prog_name="dicehub", terminal_width=width)
    assert result.exit_code == 0, result.output
    assert result.stderr == ""
    assert "\x1b" not in result.stdout
    return result.stdout


def _assert_environment(page: str) -> None:
    assert page.count("Environment:") == 1
    block = page.split("Environment:\n", 1)[1].split("\n\n", 1)[0]
    rows = [line.strip() for line in block.splitlines()]
    assert len(rows) == 3
    assert all(
        row.startswith(name + ":") for name, row in zip(_ENVIRONMENT_NAMES, rows, strict=True)
    )
    assert "Do not set with DICEHUB_SESSION_COOKIE" in rows[0]
    assert "Do not set with DICEHUB_API_KEY" in rows[1]
    # The session default origin differs from the API-key default.
    assert "https://dicehub.com" in rows[2] and "http://127.0.0.1:8080" in rows[2]
    assert all(len(line) <= 100 for line in block.splitlines())


def test_command_tree() -> None:
    # Check registration itself under the client and environment guards.
    tree = dict(_walk(get_command(app)))
    assert app.pretty_exceptions_enable is False
    assert set(EXAMPLES) == {path for path, cmd in tree.items() if not isinstance(cmd, TyperGroup)}
    forbidden = {"--api-key", "--session-cookie", "--url"}
    for path, command in tree.items():
        for param in command.params:
            if isinstance(param, TyperOption):
                assert forbidden.isdisjoint((*param.opts, *param.secondary_opts)), path
        if isinstance(command, TyperGroup):
            assert command.rich_markup_mode is None
            assert command.help and len(command.help.splitlines()) == 1, path
            assert {"help", "ls"}.isdisjoint(command.commands), path
            if "list" in command.commands:
                with Context(command) as ctx:
                    name, child, tail = command.resolve_command(ctx, ["ls", "42"])
                assert name == "list" and child is command.commands["list"] and tail == ["42"], path


def _parse_example(command: Command, line: str) -> dict[str, object]:
    words = shlex.split(line)
    assert words.pop(0) == "dicehub"
    parent = None
    name = "dicehub"
    with ExitStack() as stack:
        while True:
            context = stack.enter_context(
                command.make_context(name, words.copy(), parent=parent, resilient_parsing=False)
            )
            if not isinstance(command, TyperGroup):
                assert context.args == []
                return context.params
            next_name, child, words = command.resolve_command(context, words)
            assert next_name is not None and child is not None
            command, name, parent = child, next_name, context


def test_registered_examples_are_safe_and_parseable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, registered_cli: Command
) -> None:
    # Parse against the registered tree once. The avatar example requires an existing path.
    (tmp_path / "avatar.png").touch()
    monkeypatch.chdir(tmp_path)
    credential = re.compile(r"key|cookie|token|password|secret|\bsk-|\beyJ", re.IGNORECASE)
    tree = dict(_walk(registered_cli))
    for path, rows in EXAMPLES.items():
        command = tree[path]
        assert command.epilog and command.epilog.count("Examples:") == 1, path
        assert command.epilog.count("Environment:") == 1, path
        assert (
            tuple(line.strip() for line in command.epilog.split("Examples:\n")[1].splitlines())
            == rows
        ), path
        assert 1 <= len(rows) <= 3, path
        for line in rows:
            words = shlex.split(line)
            assert words[: len(path) + 1] == ["dicehub", *path] and len(line) <= 100, line
            for value in words[len(path) + 1 :]:
                if value != "--secret-fd":
                    assert not credential.search(value), line
            assert set(re.findall(r"https?://\S+", line)) <= {"https://dicehub.com"}, line
            _parse_example(registered_cli, line)


@pytest.mark.parametrize(
    ("path", "is_group"),
    [
        ((), True),
        (("project",), True),
        (("project", "members"), True),
        (("config", "content"), True),
        (("project", "get"), False),
    ],
)
def test_help_matches_flag_and_empty_group_invocation(
    path: tuple[str, ...], is_group: bool, registered_cli: Command
) -> None:
    page = _help(path)
    result = runner.invoke(app, ["help", *path], prog_name="dicehub")
    assert result.exit_code == 0 and result.stderr == ""
    assert result.stdout == page
    command = dict(_walk(registered_cli))[path]
    assert isinstance(command, TyperGroup) is is_group
    if isinstance(command, TyperGroup):
        empty = runner.invoke(app, list(path), prog_name="dicehub")
        assert empty.exit_code == 2 and empty.stdout == ""
        assert empty.stderr == page
        rows = page.split("Commands:\n", 1)[1].split("\n\n", 1)[0].splitlines()
        descriptions = dict(line.split(maxsplit=1) for line in rows)
        assert {"help", "ls"}.isdisjoint(descriptions)
        for name, child in command.commands.items():
            if isinstance(child, TyperGroup):
                assert descriptions[name] == child.help
    if not path:
        _assert_environment(page)
        assert "Run 'dicehub help <command>' for command help. 'ls' is an alias of 'list'." in page


@pytest.mark.parametrize("width", [40, 120])
def test_example_rows_do_not_wrap(width: int) -> None:
    path = ("group", "members", "add")
    page = _help(path, width=width)
    _assert_environment(page)
    rows = tuple(line.strip() for line in page.split("Examples:\n", 1)[1].splitlines())
    assert rows == EXAMPLES[path]


def test_nested_list_alias_in_help() -> None:
    path = ("config", "content")
    expected = _help((*path, "list"))
    assert _help((*path, "ls")) == expected
    result = runner.invoke(app, ["help", *path, "ls"], prog_name="dicehub")
    assert result.exit_code == 0 and result.stderr == ""
    assert result.stdout == expected


@pytest.mark.parametrize("word", ["help", "ls"])
def test_alias_words_remain_argument_and_option_values(word: str, registered_cli: Command) -> None:
    assert _parse_example(registered_cli, f"dicehub project get {word}")["project_id"] == word
    args = _parse_example(registered_cli, f"dicehub project list --search {word}")
    assert args["search_filter"] == word


@pytest.mark.parametrize(
    "arguments",
    [["ls"], ["project", "members", "ls"], ["project", "help"], ["help", "--version"]],
)
def test_aliases_outside_their_scope_are_usage_errors(arguments: list[str]) -> None:
    result = runner.invoke(app, arguments, prog_name="dicehub")
    assert result.exit_code == 2 and result.stdout == ""
    assert result.stderr.startswith("Error: Unknown command.")


def test_version_is_the_package_version_and_has_only_a_long_flag(registered_cli: Command) -> None:
    result = runner.invoke(app, ["--version"], prog_name="dicehub")
    assert result.exit_code == 0
    assert result.stdout == dicehub.__version__ + "\n"
    assert result.stderr == ""
    version = next(parameter for parameter in registered_cli.params if parameter.name == "version")
    assert isinstance(version, TyperOption)
    assert version.opts == ["--version"]
    assert version.secondary_opts == []
    for arguments in (["-v"], ["-V"], ["project", "--version"]):
        assert runner.invoke(app, arguments).exit_code == 2


def test_version_exits_before_command_execution() -> None:
    result = runner.invoke(app, ["--version", "project", "delete", "42", "--yes"])
    assert result.exit_code == 0
    assert result.stdout == dicehub.__version__ + "\n"
    assert result.stderr == ""
