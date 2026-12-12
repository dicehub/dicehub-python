from __future__ import annotations

import asyncio
import json
import secrets
from typing import Any

import httpx
import pytest

from dicehub import (
    APIError,
    AsyncClient,
    Client,
    ConfigurationError,
    DiceHubError,
    HTTPError,
    ProtocolError,
    RunLogContent,
    RunLogEntry,
    RunLogPage,
    SortOrder,
)

RUN = "12345678-1234-5678-abcd-567812345678"
RESOURCE = "87654321-4321-4765-abcd-876543210987"
ROOT = f"data/run/{RUN}/result/logs/"
PATH = "solver/a #1?β.csv"
KEY = ROOT + PATH
STATUS = {"succeeded": True, "error": None}
FAILED = {"succeeded": False, "error": "private rejection"}
CONTEXT = {"runId": RUN, "namespaceId": "42"}
FILE = {"resourceId": RESOURCE, "namespaceId": "42", "key": KEY, "resourceType": "FILE"}
CONTENT = "private β\r\n\x1b[31m"


def _listing(**changes: object) -> httpx.Response:
    page = {
        "status": STATUS,
        "info": {"offset": 0, "count": 1, "cursor": ""},
        "logs": [KEY],
        **changes,
    }
    return httpx.Response(200, json={"data": {"runs": {"listRunLogsById": page}}})


def _run(**changes: object) -> httpx.Response:
    data = {"status": STATUS, "run": CONTEXT, **changes}
    return httpx.Response(200, json={"data": {"runs": {"getSingleRunById": data}}})


def _file(**changes: object) -> httpx.Response:
    data = {"status": STATUS, "resource": FILE, **changes}
    return httpx.Response(200, json={"data": {"resources": {"getResourceByKey": data}}})


class _Session:
    def __init__(self, *responses: httpx.Response) -> None:
        self.cookie = secrets.token_urlsafe()
        self.requests: list[httpx.Request] = []
        self.remaining = list(responses)
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert request.url.host == "dicehub.test"
        assert request.url.scheme == "https"
        assert request.headers["cookie"] == f"_dicehub_session={self.cookie}"
        assert "authorization" not in request.headers
        assert request.headers["accept-encoding"] == "identity"
        assert self.remaining, "Unexpected request or retry"
        return self.remaining.pop(0)

    def client(self) -> Client:
        return Client(
            base_url="https://dicehub.test", session_cookie=self.cookie, transport=self.transport
        )

    def async_client(self) -> AsyncClient:
        return AsyncClient(
            base_url="https://dicehub.test", session_cookie=self.cookie, transport=self.transport
        )


def _operation(request: httpx.Request, name: str, variables: dict[str, object]) -> str:
    assert request.method == "POST"
    assert request.url.raw_path == b"/api/graphql/"
    payload = json.loads(request.content)
    assert payload["operationName"] == name
    assert payload["variables"] == variables
    query: str = payload["query"]
    assert RUN not in query and PATH not in query and "mutation" not in query
    return " ".join(query.split())


def test_list_one_page_with_fixed_query_and_run_relative_paths() -> None:
    session = _Session(_listing(info={"offset": 2, "count": 5, "cursor": "next page"}))
    with session.client() as client:
        page = client.runs.list_logs(
            run_id=RUN.upper(),
            search_filter=" solver ",
            order=SortOrder.DESC,
            offset=2,
            limit=1,
            cursor="page 2",
        )
    assert page == RunLogPage(
        logs=(RunLogEntry(run_id=RUN, path=PATH),), count=5, offset=2, cursor="next page"
    )
    query = _operation(
        session.requests[0],
        "ListRunLogs",
        {
            "runId": RUN,
            "searchFilter": " solver ",
            "order": "DESC",
            "offset": 2,
            "limit": 1,
            "cursor": "page 2",
        },
    )
    assert query == (
        "query ListRunLogs( $runId: String!, $searchFilter: String, $order: OrderTypeEnum!, "
        "$limit: Float!, $offset: Float!, $cursor: String ) { runs { "
        "listRunLogsById(runId: $runId, searchFilter: $searchFilter, order: $order, "
        "limit: $limit, offset: $offset, ahead: 1, cursor: $cursor) { "
        "status { succeeded error } info { offset count cursor } logs } } }"
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"logs": [KEY, KEY], "info": {"offset": 0, "count": 2, "cursor": ""}},
        {"logs": [ROOT + "../outside"]},
        {"logs": [ROOT + "%2fprivate"]},
        {"logs": [ROOT]},
        {"logs": ["data/run/other/result/logs/private"]},
        {"logs": [KEY, ROOT + "other"], "info": {"offset": 0, "count": 2, "cursor": ""}},
        {"logs": None},
        {"info": None},
        {"info": {"offset": 1, "count": 2, "cursor": ""}},
        {"info": {"offset": 0, "count": 0, "cursor": ""}},
        {"info": {"offset": 0, "count": 1.5, "cursor": ""}},
        {"info": {"offset": 0, "count": 2**53, "cursor": ""}},
        {"info": {"offset": 0, "count": 1, "cursor": "private\n"}},
    ],
)
def test_malformed_page_rejected_in_full(changes: dict[str, Any]) -> None:
    with _Session(_listing(**changes)).client() as client, pytest.raises(ProtocolError) as error:
        client.runs.list_logs(run_id=RUN, limit=2 if changes.get("logs") == [KEY, KEY] else 1)
    assert "private" not in str(error.value)
    assert error.value.__context__ is None


def test_page_failure_and_response_ceiling() -> None:
    session = _Session(
        _listing(status=FAILED, logs=None, info=None),
        httpx.Response(200, content=_listing().content.ljust(1024 * 1024)),
        httpx.Response(200, content=_listing().content.ljust(1024 * 1024 + 1)),
    )
    with session.client() as client:
        with pytest.raises(APIError) as error:
            client.runs.list_logs(run_id=RUN)
        assert "private" not in str(error.value)
        assert client.runs.list_logs(run_id=RUN).logs[0].path == PATH
        with pytest.raises(ProtocolError, match="larger"):
            client.runs.list_logs(run_id=RUN)


def test_get_validates_both_metadata_responses_before_exact_file_get() -> None:
    body = CONTENT.encode()
    session = _Session(
        _run(),
        _file(),
        httpx.Response(
            200,
            content=body,
            headers={
                "content-type": "text/csv; charset=utf-8",
                "content-range": f"bytes 0-{len(body) - 1}/{len(body)}",
            },
        ),
    )
    with session.client() as client:
        log = client.runs.get_log(run_id=RUN.upper(), path=PATH, max_bytes=len(body))
    assert log == RunLogContent(
        run_id=RUN, namespace_id="42", path=PATH, bytes=len(body), content=CONTENT
    )
    assert "private" not in repr(log)
    run, resource, get = session.requests
    assert _operation(run, "GetRunLog", {"runId": RUN}) == (
        "query GetRunLog($runId: String!) { runs { getSingleRunById(runId: $runId) { "
        "status { succeeded error } run { runId namespaceId } } } }"
    )
    assert "resource { resourceId namespaceId key resourceType }" in _operation(
        resource, "GetResourceByKey", {"namespaceId": "42", "key": KEY}
    )
    assert get.method == "GET" and not get.content and "range" not in get.headers
    assert get.url.raw_path == (
        f"/api/v1/storage/42/run/{RUN}/result/logs/solver/a%20%231%3F%CE%B2.csv".encode()
    )
    assert get.headers["accept"] == "text/plain, text/csv, application/octet-stream"


@pytest.mark.parametrize(
    ("responses", "error_type"),
    [
        ([_run(status=FAILED, run=None)], APIError),
        ([_run(run=None)], ProtocolError),
        ([_run(run={**CONTEXT, "runId": RESOURCE})], ProtocolError),
        ([_run(run={**CONTEXT, "namespaceId": "0/../private"})], ProtocolError),
        ([_run(), _file(status=FAILED, resource=None)], APIError),
        ([_run(), _file(resource=None)], ProtocolError),
        ([_run(), _file(resource={**FILE, "namespaceId": "43"})], ProtocolError),
        ([_run(), _file(resource={**FILE, "key": KEY + "private"})], ProtocolError),
        ([_run(), _file(resource={**FILE, "resourceType": "TEXT"})], ProtocolError),
        ([_run(), _file(resource={**FILE, "resourceId": RESOURCE.upper()})], ProtocolError),
        ([httpx.Response(200, content=_run().content.ljust(65537))], ProtocolError),
        ([_run(), httpx.Response(200, content=_file().content.ljust(65537))], ProtocolError),
    ],
)
def test_bad_metadata_stops_before_later_requests(
    responses: list[httpx.Response],
    error_type: type[DiceHubError],
) -> None:
    session = _Session(*responses)
    with session.client() as client, pytest.raises(error_type) as error:
        client.runs.get_log(run_id=RUN, path=PATH)
    assert "private" not in str(error.value)
    assert error.value.__context__ is None
    assert not session.remaining


@pytest.mark.parametrize(
    ("response", "error_type"),
    [
        (httpx.Response(206, text="private"), HTTPError),
        (httpx.Response(302, headers={"location": "https://other.test"}), HTTPError),
        (httpx.Response(200, json={"status": FAILED}), APIError),
        (httpx.Response(200, json={"status": STATUS}), ProtocolError),
        (
            httpx.Response(200, content=b"private", headers={"content-type": "image/png"}),
            ProtocolError,
        ),
        (httpx.Response(200, text="private", headers={"content-length": "3"}), ProtocolError),
        (
            httpx.Response(200, text="private", headers={"content-range": "bytes 1-7/8"}),
            ProtocolError,
        ),
        (httpx.Response(200, text="private", headers={"content-encoding": "other"}), ProtocolError),
        (
            httpx.Response(
                200,
                text="private",
                headers=[
                    ("content-type", "text/plain; charset=utf-8"),
                    ("content-type", "image/png"),
                ],
            ),
            ProtocolError,
        ),
        (
            httpx.Response(200, content=b"private\xff", headers={"content-type": "text/plain"}),
            ProtocolError,
        ),
        (httpx.Response(200, text="private too large"), ProtocolError),
        (
            httpx.Response(
                200,
                stream=httpx.ByteStream(b"private too large"),
                headers={"content-type": "text/plain"},
            ),
            ProtocolError,
        ),
    ],
)
def test_invalid_download_rejected_without_leaking_content(
    response: httpx.Response,
    error_type: type[DiceHubError],
) -> None:
    session = _Session(_run(), _file(), response)
    with session.client() as client, pytest.raises(error_type) as error:
        client.runs.get_log(run_id=RUN, path=PATH, max_bytes=8)
    assert "private" not in str(error.value.as_dict())
    assert error.value.__context__ is None
    assert len(session.requests) == 3


def test_async_session_defaults_empty_file_and_partial_range_rejection() -> None:
    session = _Session(
        _listing(),
        _run(),
        _file(),
        httpx.Response(
            200,
            content=b"",
            headers={
                "content-type": "application/octet-stream",
                "content-range": "bytes 0--1/0",
            },
        ),
        _run(),
        _file(),
        httpx.Response(200, text="private", headers={"content-range": "bytes 0-6/8"}),
    )

    async def run() -> None:
        async with session.async_client() as client:
            page = await client.runs.list_logs(run_id=RUN)
            log = await client.runs.get_log(run_id=RUN, path=page.logs[0].path)
            assert log.content == "" and log.bytes == 0
            with pytest.raises(ProtocolError, match="range"):
                await client.runs.get_log(run_id=RUN, path=PATH)

    asyncio.run(run())
    _operation(
        session.requests[0],
        "ListRunLogs",
        {
            "runId": RUN,
            "searchFilter": None,
            "order": "ASC",
            "offset": 0,
            "limit": 20,
            "cursor": None,
        },
    )
    assert len(session.requests) == 7


def test_saved_logs_never_use_api_keys_or_fall_back_to_graphql() -> None:
    transport = _Session().transport
    key, cookie = secrets.token_urlsafe(), secrets.token_urlsafe()

    async def run() -> None:
        async with (
            AsyncClient(api_key=key, transport=transport) as managed,
            AsyncClient(session_cookie=cookie, api_protocol="rest_v2", transport=transport) as rest,
        ):
            for client in (managed, rest):
                with pytest.raises(ConfigurationError):
                    await client.runs.list_logs(run_id=RUN)
                with pytest.raises(ConfigurationError):
                    await client.runs.get_log(run_id=RUN, path=PATH)

    asyncio.run(run())
    with (
        Client(api_key=key, transport=transport) as managed,
        Client(session_cookie=cookie, api_protocol="rest_v2", transport=transport) as rest,
    ):
        for client in (managed, rest):
            with pytest.raises(ConfigurationError):
                client.runs.list_logs(run_id=RUN)
            with pytest.raises(ConfigurationError):
                client.runs.get_log(run_id=RUN, path=PATH)


@pytest.mark.parametrize(
    "path",
    [
        "",
        "/absolute",
        "a//b",
        ".",
        "a/../b",
        "a\\b",
        "%2e",
        "a\nb",
        "x" * 256,
        "/".join(["x" * 250] * 4),
    ],
)
def test_invalid_log_path_stops_before_http(path: str) -> None:
    with _Session().client() as client, pytest.raises(ConfigurationError):
        client.runs.get_log(run_id=RUN, path=path)


@pytest.mark.parametrize("maximum", [0, True, 2 * 1024 * 1024 + 1])
def test_bad_byte_limit_stops_before_http(maximum: int) -> None:
    with _Session().client() as client, pytest.raises(ConfigurationError):
        client.runs.get_log(run_id=RUN, path=PATH, max_bytes=maximum)


@pytest.mark.parametrize(
    "variables",
    [
        {"run_id": "bad"},
        {"search_filter": "x" * 257},
        {"order": "ASC"},
        {"limit": 51},
        {"offset": 2**31},
        {"cursor": "\n"},
    ],
)
def test_bad_list_input_stops_before_http(variables: dict[str, Any]) -> None:
    with _Session().client() as client, pytest.raises(ConfigurationError):
        client.runs.list_logs(**{"run_id": RUN, **variables})
