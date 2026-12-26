"""Check a frozen executable without credentials or a running server."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

COMMANDS = (
    (),
    ("auth", "status"),
    ("project", "members"),
    ("run", "watch"),
    ("run", "logs", "list"),
    ("run", "logs", "get"),
    ("run", "start"),
)


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: executable.py EXECUTABLE")
    executable = Path(sys.argv[1]).resolve(strict=True)
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("DICEHUB_")
    }
    for command in COMMANDS:
        result = subprocess.run(
            [str(executable), *command, "--help"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            env=environment,
        )
        assert result.returncode == 0, (command, result.stderr)
        assert "Usage" in result.stdout, command
        if not command:
            rows = result.stdout.split("Commands:\n", 1)[1].split("\n\n", 1)[0].splitlines()
            commands = {line.split(maxsplit=1)[0] for line in rows}
            for name in (
                "auth",
                "api-key",
                "app",
                "config",
                "group",
                "project",
                "resource",
                "run",
                "template",
            ):
                assert name in commands, name
    print(f"Verified {len(COMMANDS)} executable help commands.")


if __name__ == "__main__":
    main()
