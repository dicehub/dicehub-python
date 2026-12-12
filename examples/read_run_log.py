"""List saved logs or verify one UTF-8 log without printing its contents."""

from __future__ import annotations

import json
import os

import dicehub as dh


def main() -> None:
    run_id = os.environ["DICEHUB_RUN_ID"]
    path = os.environ.get("DICEHUB_LOG_PATH")
    with dh.Client(
        base_url=os.environ.get("DICEHUB_URL", "https://dicehub.com"),
        session_cookie=os.environ["DICEHUB_SESSION_COOKIE"],
    ) as client:
        if path is None:
            page = client.runs.list_logs(run_id=run_id)
            for entry in page.logs:
                print(json.dumps(entry.model_dump(mode="json"), ensure_ascii=True))
        else:
            log = client.runs.get_log(run_id=run_id, path=path)
            print(json.dumps({"path": log.path, "bytes": log.bytes}, ensure_ascii=True))


if __name__ == "__main__":
    main()
