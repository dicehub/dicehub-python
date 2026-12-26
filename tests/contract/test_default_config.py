from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import httpx
import pytest

from dicehub import APIError, AsyncClient, Client, ConfigurationError, MutationOutcomeUnknownError


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "case", ["ok", "rest_v1", "rejection", "unreadable", "timeout", "api_key", "bad_id"]
)
def test_default_config_is_session_only_and_sent_once(asynchronous: bool, case: str) -> None:
    calls: list[str] = []
    config_id = "" if case == "bad_id" else "301"
    credential = uuid4().hex

    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body["operationName"])
        assert "authorization" not in request.headers
        assert "cookie" in request.headers
        assert body["variables"] == {"configId": config_id}
        assert "mutation SetDefaultConfig($configId: String!)" in body["query"]
        assert "setDefaultConfig(configId: $configId)" in body["query"]
        if case == "timeout":
            raise httpx.ReadTimeout("private response")
        if case == "unreadable":
            return httpx.Response(200, json={"data": {"configs": {}}})
        accepted = case in {"ok", "rest_v1"}
        status = {"succeeded": accepted, "error": None if accepted else "private response"}
        return httpx.Response(
            200, json={"data": {"configs": {"setDefaultConfig": {"status": status}}}}
        )

    async def perform_async() -> None:
        async with AsyncClient(
            base_url="https://dicehub.test",
            api_key=credential if case == "api_key" else None,
            session_cookie=None if case == "api_key" else credential,
            read_api="rest_v1" if case == "rest_v1" else "graphql",
            transport=httpx.MockTransport(handle),
        ) as client:
            await client.configs.set_default(config_id=config_id)

    def perform() -> None:
        if asynchronous:
            asyncio.run(perform_async())
            return
        with Client(
            base_url="https://dicehub.test",
            api_key=credential if case == "api_key" else None,
            session_cookie=None if case == "api_key" else credential,
            read_api="rest_v1" if case == "rest_v1" else "graphql",
            transport=httpx.MockTransport(handle),
        ) as client:
            client.configs.set_default(config_id=config_id)

    if case in {"ok", "rest_v1"}:
        perform()
    elif case in {"api_key", "bad_id"}:
        with pytest.raises(ConfigurationError):
            perform()
        assert calls == []
        return
    else:
        with pytest.raises(
            APIError if case == "rejection" else MutationOutcomeUnknownError
        ) as error:
            perform()
        assert "private response" not in str(error.value)
        assert error.value.__context__ is None
    assert calls == ["SetDefaultConfig"]
