"""Result files and saved logs of study runs are in the folder of the study."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from dicehub import (
    APIError,
    AsyncClient,
    Client,
    ConfigurationError,
    ProtocolError,
    RunLogEntry,
    RunResultFolder,
    SortOrder,
)

RUN = "12345678-1234-5678-abcd-567812345678"
STUDY = "22222222-3333-4444-8555-666666666666"
RESOURCE = "87654321-4321-4765-abcd-876543210987"
OUTPUT = f"data/config/7/studies/{STUDY}/results/solving"
FOLDER = OUTPUT.removeprefix("data/")
STATUS = {"succeeded": True, "error": None}
DENIED = {"succeeded": False, "error": "PERMISSIONS_ERROR"}
RUN_FOLDER = RunResultFolder(run_id=RUN, namespace_id="42", path=f"run/{RUN}/result")
STUDY_FOLDER = RunResultFolder(run_id=RUN, namespace_id="42", path=FOLDER)


class _Server:
    def __init__(self, **run: object) -> None:
        self.run = {
            "runId": RUN,
            "namespaceId": "42",
            "state": "FINISHED",
            "studyId": STUDY,
            "outputData": [OUTPUT],
            **run,
        }
        self.denied: set[str] = set()
        self.key = f"{OUTPUT}/logs/solver/log.txt"
        self.resource: dict[str, object] = {}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            self.calls.append((request.url.path, {}))
            if request.url.path.startswith("/api/v1/storage/"):
                return httpx.Response(200, text="log text")
            info = {"offset": 0, "count": 1, "cursor": ""}
            return httpx.Response(200, json={"resources": [self._file()], "info": info})
        payload = json.loads(request.content)
        name = payload["operationName"]
        self.calls.append((name, payload["variables"]))
        body: dict[str, object] = {"status": DENIED if name in self.denied else STATUS}
        info = {"offset": 0, "count": 1, "cursor": ""}
        if name in ("GetRunOutputFolder", "GetRunOutputPaths"):
            last = "state" if name == "GetRunOutputFolder" else "outputData"
            fields = ("runId", "namespaceId", "studyId", last)
            run = None if name in self.denied else {field: self.run[field] for field in fields}
            return _data("runs", "getSingleRunById", {**body, "run": run})
        if name == "ListRunLogs":
            key = f"data/run/{RUN}/result/logs/a.log"
            return _data("runs", "listRunLogsById", {**body, "info": info, "logs": [key]})
        if name == "ListResources":
            files = {**body, "info": info, "resources": [self._file()]}
            return _data("resources", "listResources", files)
        assert name == "GetResourceByKey"
        return _data("resources", "getResourceByKey", {**body, "resource": self._file()})

    def _file(self) -> dict[str, object]:
        return {
            "resourceId": RESOURCE,
            "namespaceId": "42",
            "key": self.key,
            "resourceType": "FILE",
            **self.resource,
        }

    @property
    def names(self) -> list[str]:
        return [name for name, _ in self.calls]

    def read(self, method: str, *, api_key: bool = False, **arguments: Any) -> Any:
        """Call one runs method with both clients and require the same result and requests."""
        options: dict[str, Any] = {
            "base_url": "https://dicehub.test",
            "transport": httpx.MockTransport(self),
            **({"api_key": "test-key"} if api_key else {"session_cookie": "test-cookie"}),
        }

        async def read_async() -> object:
            async with AsyncClient(**options) as client:
                return await getattr(client.runs, method)(run_id=RUN, **arguments)

        def read_sync() -> object:
            with Client(**options) as client:
                return getattr(client.runs, method)(run_id=RUN, **arguments)

        def outcome(read: Callable[[], object]) -> tuple[object, list[tuple[str, dict[str, Any]]]]:
            self.calls = []
            try:
                return read(), self.calls
            except (APIError, ProtocolError, ConfigurationError) as error:
                return error, self.calls

        result, calls = outcome(read_sync)
        async_result, async_calls = outcome(lambda: asyncio.run(read_async()))
        assert calls == async_calls
        if isinstance(result, Exception):
            assert type(result) is type(async_result) and str(result) == str(async_result)
            raise result
        assert result == async_result
        return result


def _data(domain: str, field: str, body: object) -> httpx.Response:
    return httpx.Response(200, json={"data": {domain: {field: body}}})


@pytest.mark.parametrize(
    "run",
    [
        {"studyId": None, "outputData": ["data/config/unexpected"]},
        {"state": "RUNNING"},
        {"state": "SYNCHRONIZING"},
    ],
)
def test_ordinary_and_active_runs_need_no_output_paths(run: dict[str, object]) -> None:
    server = _Server(**run)
    server.denied = {"GetRunOutputPaths"}
    assert server.read("get_result_folder", api_key=True) == RUN_FOLDER
    assert server.names == ["GetRunOutputFolder"]


@pytest.mark.parametrize("state", ["FINISHED", "STOPPED", "FAILED", "INTERRUPTED", "CANCELED"])
def test_ended_study_run_uses_the_study_folder(state: str) -> None:
    server = _Server(state=state)
    assert server.read("get_result_folder", api_key=True) == STUDY_FOLDER
    assert server.names == ["GetRunOutputFolder", "GetRunOutputPaths"]


@pytest.mark.parametrize("outputs", [None, [], ["data/run/other/result"]])
def test_older_study_run_uses_the_run_folder(outputs: object) -> None:
    assert _Server(outputData=outputs).read("get_result_folder") == RUN_FOLDER


@pytest.mark.parametrize(
    "outputs",
    [
        [OUTPUT, OUTPUT],
        [OUTPUT.replace(STUDY, RUN)],
        [OUTPUT.replace("config/7", "config/0")],
        [OUTPUT + "/private"],
        [OUTPUT.replace("solving", "..")],
        [OUTPUT + "\n"],
        ["data/config/private"],
    ],
)
def test_invalid_output_location_is_rejected(outputs: list[str]) -> None:
    with pytest.raises(ProtocolError) as error:
        _Server(outputData=outputs).read("get_result_folder")
    assert "private" not in str(error.value) and error.value.__context__ is None


def test_missing_permission_for_output_paths_names_the_permission() -> None:
    server = _Server()
    server.denied = {"GetRunOutputPaths"}
    with pytest.raises(APIError, match="VIEW_RUN") as error:
        server.read("get_result_folder", api_key=True)
    assert error.value.as_dict()["code"] == "API_ERROR"


def test_invalid_run_id_stops_before_http() -> None:
    server = _Server()
    with Client(session_cookie="test-cookie", transport=httpx.MockTransport(server)) as client:
        with pytest.raises(ConfigurationError):
            client.runs.get_result_folder(run_id="bad")
    assert server.calls == []


def test_study_logs_are_listed_and_read_from_the_study_folder() -> None:
    server = _Server()
    page = server.read("list_logs", search_filter="log", order=SortOrder.DESC, limit=5)
    assert page.logs == (RunLogEntry(run_id=RUN, path="solver/log.txt"),)
    assert server.names == ["GetRunOutputFolder", "GetRunOutputPaths", "ListResources"]
    assert server.calls[-1][1] == {
        "namespaceId": "42",
        "path": f"{OUTPUT}/logs",
        "resourceType": "FILE",
        "searchFilter": "log",
        "deep": True,
        "order": "DESC",
        "offset": 0,
        "limit": 5,
        "cursor": None,
    }

    log = server.read("get_log", path="solver/log.txt")
    assert (log.path, log.content, log.bytes) == ("solver/log.txt", "log text", 8)
    assert server.calls[-2:] == [
        ("GetResourceByKey", {"namespaceId": "42", "key": server.key}),
        (f"/api/v1/storage/42/{FOLDER}/logs/solver/log.txt", {}),
    ]


@pytest.mark.parametrize(
    "resource",
    [
        {"namespaceId": "43"},
        {"resourceType": "TEXT"},
        {"key": f"{OUTPUT}/other/a.log"},
        {"key": f"data/run/{RUN}/result/logs/a.log"},
        {"key": f"{OUTPUT}/logs/%2fprivate"},
    ],
)
def test_study_log_list_rejects_unexpected_entries(resource: dict[str, object]) -> None:
    server = _Server()
    server.resource = resource
    with pytest.raises(ProtocolError):
        server.read("list_logs")


def test_log_list_works_without_permission_to_read_the_run() -> None:
    server = _Server()
    server.denied = {"GetRunOutputFolder"}
    assert server.read("list_logs").logs == (RunLogEntry(run_id=RUN, path="a.log"),)
    assert server.names == ["GetRunOutputFolder", "ListRunLogs"]
    with pytest.raises(APIError):
        server.read("get_log", path="a.log")
    assert server.names == ["GetRunOutputFolder"]


def test_other_run_errors_do_not_fall_back_to_the_ordinary_list() -> None:
    server = _Server(namespaceId="0")
    with pytest.raises(ProtocolError):
        server.read("list_logs")
    assert server.names == ["GetRunOutputFolder"]


def test_rest_reads_keep_the_run_lookup_on_graphql() -> None:
    server = _Server(studyId=None)
    with Client(
        base_url="https://dicehub.test",
        session_cookie="test-cookie",
        read_api="rest_v1",
        transport=httpx.MockTransport(server),
    ) as client:
        assert client.runs.list_logs(run_id=RUN).logs[0].path == "a.log"
        assert server.names == ["GetRunOutputFolder", "ListRunLogs"]
        server.run["studyId"] = STUDY
        server.calls = []
        assert client.runs.list_logs(run_id=RUN).logs[0].path == "solver/log.txt"
    assert server.names[:2] == ["GetRunOutputFolder", "GetRunOutputPaths"]
    assert server.names[2].startswith("/api/v1/")
