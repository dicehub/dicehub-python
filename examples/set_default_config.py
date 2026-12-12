"""Select the default configuration using a session with EDIT_APP."""

from __future__ import annotations

import os

import dicehub as dh


def main() -> None:
    if "DICEHUB_API_KEY" in os.environ:
        raise SystemExit("Use only a session for this operation.")
    if os.environ.get("DICEHUB_CONFIRM_DEFAULT") != "1":
        raise SystemExit("Set DICEHUB_CONFIRM_DEFAULT=1 to confirm the change.")
    with dh.Client(
        base_url=os.environ.get("DICEHUB_URL", "https://dicehub.com"),
        session_cookie=os.environ["DICEHUB_SESSION_COOKIE"],
    ) as client:
        client.configs.set_default(config_id=os.environ["DICEHUB_CONFIG_ID"])


if __name__ == "__main__":
    main()
