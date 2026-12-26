from __future__ import annotations

import subprocess
import sys
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

from typer.core import TyperGroup
from typer.main import get_command

import dicehub
from dicehub.cli.app import app

# Source tests own public API assertions; this script checks installation and command registration.
DOMAINS = (
    "api_keys",
    "apps",
    "auth",
    "configs",
    "groups",
    "projects",
    "resources",
    "runs",
    "storage",
    "studies",
    "teams",
    "templates",
    "users",
)
COMMANDS = {
    (): ("auth", "api-key", "app", "config", "group", "project", "run", "team", "template", "user"),
    ("api-key",): ("list", "get", "permissions", "create", "update", "revoke"),
    ("app",): ("create", "update", "delete", "get-by-route", "roles", "members"),
    ("app", "members"): ("list-users", "list-teams", "add", "update", "remove"),
    ("config",): ("create", "delete", "list", "get", "import-geometry", "set-default"),
    ("file",): ("list", "download"),
    ("group",): (
        "list",
        "get",
        "get-by-route",
        "update",
        "create",
        "delete",
        "move",
        "roles",
        "avatar",
        "members",
    ),
    ("group", "avatar"): ("set", "clear"),
    ("group", "members"): ("list-users", "list-teams", "add", "update", "remove"),
    ("project",): (
        "list",
        "get",
        "get-by-route",
        "create",
        "update",
        "move",
        "delete",
        "roles",
        "members",
    ),
    ("project", "members"): ("list-users", "list-teams", "add", "update", "remove"),
    ("run",): (
        "list",
        "get",
        "status",
        "wait",
        "watch",
        "start",
        "stop",
        "download-results",
        "logs",
    ),
    ("run", "logs"): ("list", "get"),
    ("team",): ("get-by-route",),
    ("template",): ("list", "get", "get-by-route"),
    ("study",): ("start", "list", "get", "status", "wait", "stop"),
    ("user",): ("search", "resolve"),
    ("api-key", "create"): (),
    ("app", "list"): (),
    ("app", "get"): (),
    ("auth", "status"): (),
    ("config", "content"): ("set-values",),
    ("group", "get-by-route"): (),
    ("group", "update"): (),
    ("template", "get-by-route"): (),
    ("run", "start"): (),
    ("run", "stop"): (),
}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: installed_package.py VERSION_FILE")
    environment_path = Path(sys.prefix).resolve()
    package_path = Path(dicehub.__file__).resolve()
    assert package_path.is_relative_to(environment_path), (package_path, environment_path)
    assert package_path.with_name("py.typed").is_file()
    expected_version = Path(sys.argv[1]).read_text().strip()
    assert version("dicehub-python") == expected_version
    assert dicehub.__version__ == expected_version
    for domain in DOMAINS:
        module = import_module(f"dicehub.{domain}")
        assert module.__file__ is not None, domain
        assert Path(module.__file__).resolve().is_relative_to(environment_path), domain

    root = get_command(app)
    for path, expected in COMMANDS.items():
        command = root
        for word in path:
            assert isinstance(command, TyperGroup), path
            command = command.commands[word]
        if expected:
            assert isinstance(command, TyperGroup), path
            assert set(expected) <= command.commands.keys(), path

    # Start the installed console script once, with a nested leaf that uses options.
    executable = Path(sys.executable).with_name("dicehub")
    result = subprocess.run(
        [str(executable), "project", "list", "--help"],
        capture_output=True,
        check=False,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "Usage" in result.stdout and "--limit" in result.stdout


if __name__ == "__main__":
    main()
