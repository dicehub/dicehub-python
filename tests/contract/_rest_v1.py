"""Run one public call through either client with REST v1 reads and a mock server."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

import httpx

from dicehub import AsyncClient, Client

CLIENT_TYPES = (Client, AsyncClient)


def run_call(
    client_type: type[Client] | type[AsyncClient],
    handler: Callable[[httpx.Request], httpx.Response],
    call: Callable[[Any], Any],
    **options: Any,
) -> Any:
    if "api_key" not in options:
        options.setdefault("session_cookie", "test-session-secret")
    settings: dict[str, Any] = {
        "base_url": "https://dicehub.test",
        "read_api": "rest_v1",
        "transport": httpx.MockTransport(handler),
        **options,
    }
    if issubclass(client_type, Client):
        with client_type(**settings) as client:
            return call(client)

    async def result() -> Any:
        async with client_type(**settings) as client:
            return await call(client)

    return asyncio.run(result())
