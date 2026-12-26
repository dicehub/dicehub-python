"""Read-only check against a local deployment with known eligible and private users."""

from __future__ import annotations

import os

import pytest

from dicehub import Client
from dicehub.errors import APIError


@pytest.mark.live
@pytest.mark.integration
def test_membership_search_respects_visibility_and_key_scope() -> None:
    if (
        os.environ.get("DICEHUB_LIVE_TEST") != "1"
        or os.environ.get("DICEHUB_LIVE_MEMBERSHIP_SEARCH_TEST") != "1"
    ):
        pytest.skip("Set DICEHUB_LIVE_TEST=1 and DICEHUB_LIVE_MEMBERSHIP_SEARCH_TEST=1.")

    namespace = os.environ["DICEHUB_LIVE_NAMESPACE_ID"]
    outside = os.environ["DICEHUB_LIVE_OUTSIDE_NAMESPACE_ID"]
    eligible = os.environ["DICEHUB_LIVE_ELIGIBLE_USERNAME"]
    private = os.environ["DICEHUB_LIVE_PRIVATE_USERNAME"]
    assert outside != namespace
    assert eligible.casefold() != private.casefold()
    with Client(
        base_url=os.environ.get("DICEHUB_URL", "http://127.0.0.1:18090"),
        api_key=os.environ["DICEHUB_API_KEY"],
    ) as client:
        allowed = client.users.search_membership_candidates(
            namespace_id=namespace, search_filter=eligible
        )
        assert any(item.username.casefold() == eligible.casefold() for item in allowed)
        filtered = client.users.search_membership_candidates(
            namespace_id=namespace, search_filter=private
        )
        assert all(item.username.casefold() != private.casefold() for item in filtered)
        with pytest.raises(APIError):
            client.users.search_membership_candidates(namespace_id=outside, search_filter=eligible)
