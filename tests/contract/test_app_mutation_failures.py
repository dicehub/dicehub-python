from __future__ import annotations

import httpx
import pytest

from dicehub import APIError
from tests.contract._graphql import api_key_client as _client
from tests.contract._graphql import status as _status
from tests.contract._mutations import unknown_outcome
from tests.contract.test_apps import _mutation_response


@pytest.mark.parametrize("failure", ["transport", "protocol"])
def test_update_ambiguity_is_non_retryable_and_not_retried(failure: str) -> None:
    with unknown_outcome(_client, failure) as client:
        client.apps.update(app_id="101", description="Updated")


def test_update_maps_status_failure_without_server_details() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json=_mutation_response(
                "updateApp",
                status=_status(succeeded=False, error="sentinel-server-secret"),
            ),
            request=request,
        )
    )

    with _client(transport) as client, pytest.raises(APIError) as captured:
        client.apps.update(app_id="101", description="Updated")

    assert "sentinel-server-secret" not in str(captured.value)


@pytest.mark.parametrize("failure", ["transport", "protocol"])
def test_delete_ambiguity_is_non_retryable_and_not_retried(failure: str) -> None:
    with unknown_outcome(_client, failure) as client:
        client.apps.delete(app_id="101")


def test_delete_maps_status_failure_without_server_details() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json=_mutation_response(
                "deleteApp",
                status=_status(succeeded=False, error="sentinel-server-secret"),
            ),
            request=request,
        )
    )

    with _client(transport) as client, pytest.raises(APIError) as captured:
        client.apps.delete(app_id="101")

    assert "sentinel-server-secret" not in str(captured.value)
