from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import httpx
import pytest

import dicehub as dh
import dicehub.studies.service as service

STUDY = str(uuid4())
RUN = str(uuid4())
TARGET = {"configId": "42", "studyId": STUDY}
OK = {"succeeded": True, "error": None}


def record(state: str = "FINISHED") -> dict[str, object]:
    return {
        **TARGET,
        "appId": "15",
        "bootstrapRunId": RUN,
        "state": state,
        "stopRequested": False,
        "createdAt": "2026-10-12T10:00:00Z",
        "updatedAt": "2026-10-12T10:15:00Z",
        "runs": [{"runId": str(uuid4()), "state": "FINISHED", "stage": 1, "flow": "meshing"}],
    }


def reply(field: str, **values: object) -> httpx.Response:
    return httpx.Response(200, json={"data": {"studies": {field: {"status": OK, **values}}}})


def test_lifecycle_and_exact_targets() -> None:
    operations = []

    def handler(request: httpx.Request) -> httpx.Response:
        msg = json.loads(request.content)
        operation = msg["operationName"]
        operations.append(operation)
        variables = msg["variables"]
        assert STUDY not in msg["query"]
        if operation == "ListStudies":
            assert variables == {"configId": "42", "limit": 1, "offset": 1}
            return reply("listStudies", studies=[record()], hasMore=True)
        if operation == "StartStudy":
            assert variables == {
                "configId": "42",
                "machineTypeId": "LOCAL",
                "stages": ["meshing", "solving"],
                "nodeCount": 1,
                "cpuCount": 4,
                "configuration": "1",
                "windDirections": [0, 90],
                "sourceStudyId": STUDY,
            }
            return reply("startStudy", study=record("PREPARING"))
        assert variables == TARGET
        if operation == "GetStudy":
            return reply("getStudy", study=record())
        assert operation == "StopStudy"
        return reply("stopStudy")

    with dh.Client(api_key=uuid4().hex, transport=httpx.MockTransport(handler)) as client:
        studies = client.studies
        assert (
            studies.start(
                config_id="42",
                machine_type_id="LOCAL",
                stages=["meshing", "solving"],
                cpu_count=4,
                wind_directions=(0, 90),
                source_study_id=STUDY,
            ).state
            == "PREPARING"
        )
        page = studies.list(config_id="42", limit=1, offset=1)
        assert page.has_more and page.studies[0].runs[0].state is dh.RunState.FINISHED
        assert studies.status(config_id="42", study_id=STUDY.upper()).study_id == STUDY
        studies.stop(config_id="42", study_id=STUDY)
    assert operations == ["StartStudy", "ListStudies", "GetStudy", "StopStudy"]


@pytest.mark.parametrize(
    "bad",
    [
        {"configId": "41"},
        {"studyId": str(uuid4())},
        {"state": "PRIVATE"},
        {"runs": [{"runId": RUN, "state": "FAILED", "stage": False, "flow": None}]},
    ],
)
def test_untrusted_or_unrelated_record(bad: dict[str, object]) -> None:
    transport = httpx.MockTransport(lambda _: reply("getStudy", study={**record(), **bad}))
    with (
        dh.Client(api_key=uuid4().hex, transport=transport) as client,
        pytest.raises(dh.ProtocolError) as err,
    ):
        client.studies.get(config_id="42", study_id=STUDY)
    assert err.value.__context__ is None and "PRIVATE" not in str(err.value)


def test_reject_duplicate_and_nonprogress_pages() -> None:
    pages = iter([[record(), record()], []])
    transport = httpx.MockTransport(
        lambda _: reply("listStudies", studies=next(pages), hasMore=True)
    )
    with dh.Client(api_key=uuid4().hex, transport=transport) as client:
        for _ in range(2):
            with pytest.raises(dh.ProtocolError):
                client.studies.list(config_id="42")


def test_unknown_start_is_sent_once_and_redacted() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return reply("startStudy", study={"private": "server-body"})

    with dh.Client(api_key=uuid4().hex, transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(dh.MutationOutcomeUnknownError) as err:
            client.studies.start(config_id="42", machine_type_id="LOCAL", stages=["meshing"])
    assert len(calls) == 1 and err.value.__context__ is None
    assert "server-body" not in str(err.value.as_dict())
    assert "List the studies" in str(err.value)


def test_no_automatic_study_submission() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["operationName"] == "StartRun"
        payload = {"status": {"succeeded": False, "error": "STUDY_REQUIRED"}, "run": None}
        return httpx.Response(200, json={"data": {"configs": {"startRun": payload}}})

    with dh.Client(api_key=uuid4().hex, transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(dh.StudyRequiredError):
            client.runs.start(config_id="42", machine_type_id="LOCAL")


def test_no_invalid_requests() -> None:
    def unexpected(_: httpx.Request) -> httpx.Response:
        pytest.fail("No network request expected")

    transport = httpx.MockTransport(unexpected)
    with dh.Client(api_key=uuid4().hex, transport=transport) as client:
        for stages in ([], ["meshing", "meshing"], ["unknown"]):
            with pytest.raises(dh.ConfigurationError):
                client.studies.start(config_id="42", stages=stages, machine_type_id="LOCAL")
        with pytest.raises(dh.ConfigurationError):
            client.studies.start(
                config_id="42",
                stages=["solving"],
                machine_type_id="LOCAL",
                wind_directions=[0, 360],
            )
        with pytest.raises(dh.ConfigurationError):
            client.studies.list(config_id="42", limit=51)


def test_studies_use_graphql_with_rest_reads() -> None:
    operations = []

    def handler(request: httpx.Request) -> httpx.Response:
        operation = json.loads(request.content)["operationName"]
        operations.append((request.method, operation))
        if operation == "ListStudies":
            return reply("listStudies", studies=[record()], hasMore=False)
        if operation == "GetStudy":
            return reply("getStudy", study=record())
        return reply("stopStudy")

    transport = httpx.MockTransport(handler)
    with dh.Client(api_key=uuid4().hex, transport=transport, read_api="rest_v1") as client:
        assert client.studies.list(config_id="42").studies[0].study_id == STUDY
        client.studies.get(config_id="42", study_id=STUDY)
        client.studies.stop(config_id="42", study_id=STUDY)
    assert operations == [("POST", "ListStudies"), ("POST", "GetStudy"), ("POST", "StopStudy")]


def test_wait_uses_deadline_and_failure_state(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([0.0, 0.0, 1.0, 2.0, 2.0, 2.0])
    monkeypatch.setattr(service, "monotonic", lambda: next(clock))
    states = iter(["RUNNING", "FAILED"])
    transport = httpx.MockTransport(lambda _: reply("getStudy", study=record(next(states))))
    with dh.Client(api_key=uuid4().hex, transport=transport) as client:
        with pytest.raises(dh.StudyTimeoutError):
            client.studies.wait(config_id="42", study_id=STUDY, timeout=1, interval=1)
        with pytest.raises(dh.StudyFailedError) as err:
            client.studies.wait(config_id="42", study_id=STUDY, timeout=5)
        assert err.value.study.state == "FAILED"


def test_async_wait_and_uncertain_stop() -> None:
    calls = []

    async def handler(request: httpx.Request) -> httpx.Response:
        msg = json.loads(request.content)
        assert msg["variables"] == TARGET
        calls.append(msg["operationName"])
        if msg["operationName"] == "StopStudy":
            raise httpx.ReadError("hidden")
        return reply("getStudy", study=record("STOPPED"))

    async def run() -> None:
        async with dh.AsyncClient(
            api_key=uuid4().hex, transport=httpx.MockTransport(handler)
        ) as client:
            assert (
                await client.studies.wait(config_id="42", study_id=STUDY, timeout=5)
            ).state == "STOPPED"
            with pytest.raises(dh.MutationOutcomeUnknownError) as err:
                await client.studies.stop(config_id="42", study_id=STUDY)
            assert err.value.__context__ is None

    asyncio.run(run())
    assert calls == ["GetStudy", "StopStudy"]
