"""List eligible user IDs and usernames for a group, project, or app."""

from __future__ import annotations

import json
import os

import dicehub as dh


def main() -> None:
    with dh.Client(
        base_url=os.environ.get("DICEHUB_URL", "https://dicehub.com"),
        api_key=os.environ["DICEHUB_API_KEY"],
    ) as client:
        candidates = client.users.search_membership_candidates(
            namespace_id=os.environ["DICEHUB_NAMESPACE_ID"],
            search_filter=os.environ["DICEHUB_MEMBER_SEARCH"],
        )
    print(json.dumps([item.model_dump(mode="json") for item in candidates], ensure_ascii=True))


if __name__ == "__main__":
    main()
