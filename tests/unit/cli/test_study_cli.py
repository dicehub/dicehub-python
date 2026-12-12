from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from dicehub import Study, StudyPage, StudyTimeoutError
from dicehub.cli.app import app
from dicehub.cli.commands import study as study_commands

runner = CliRunner()
STUDY_ID = "87654321-4321-6789-a234-567812345678"
CONFIG = ["--config-id", "42"]
START = ["start", *CONFIG, "--machine-type-id", "dh1_4x", "--stage", "meshing"]
NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)
STUDY = Study(
    app_id="41",
    config_id="42",
    study_id=STUDY_ID,
    bootstrap_run_id="12345678-1234-5678-9234-567812345678",
    state="RUNNING",
    stop_requested=False,
    created_at=NOW,
    updated_at=NOW,
    runs=(),
)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    constructor = MagicMock()
    monkeypatch.setattr(study_commands, "Client", constructor)
    monkeypatch.setenv("DICEHUB_API_KEY", secrets.token_urlsafe())
    monkeypatch.delenv("DICEHUB_SESSION_COOKIE", raising=False)
    return constructor


@pytest.mark.parametrize("arguments", [START, ["stop", STUDY_ID, *CONFIG]])
def test_study_write_needs_confirmation_before_client(
    client: MagicMock, arguments: list[str]
) -> None:
    result = runner.invoke(app, ["study", *arguments])
    assert result.exit_code == 2
    assert json.loads(result.stdout)["error"]["code"] == "CONFIGURATION_ERROR"
    client.assert_not_called()


def test_start_forwards_ordered_stages_and_directions(client: MagicMock) -> None:
    service = client.return_value.__enter__.return_value.studies
    service.start.return_value = STUDY
    result = runner.invoke(
        app,
        [
            "studies",
            *START,
            "--stage",
            "solving",
            "--node-count",
            "2",
            "--cpu-count",
            "4",
            "--configuration",
            "1",
            "--wind-direction",
            "90",
            "--wind-direction",
            "0",
            "--source-study-id",
            STUDY_ID,
            "--force",
        ],
    )
    assert result.exit_code == 0, result.output
    service.start.assert_called_once_with(
        config_id="42",
        machine_type_id="dh1_4x",
        stages=["meshing", "solving"],
        node_count=2,
        cpu_count=4,
        configuration="1",
        wind_directions=[90, 0],
        source_study_id=STUDY_ID,
    )
    assert json.loads(result.stdout) == {
        "schema_version": "dicehub.cli/v1",
        "ok": True,
        "data": {"study": STUDY.model_dump(mode="json")},
        "error": None,
    }


def test_list_alias_preserves_page_metadata(client: MagicMock) -> None:
    service = client.return_value.__enter__.return_value.studies
    service.list.return_value = StudyPage(studies=(STUDY,), offset=3, limit=1, has_more=True)
    result = runner.invoke(app, ["studies", "ls", *CONFIG, "--limit", "1", "--offset", "3"])
    assert result.exit_code == 0, result.output
    service.list.assert_called_once_with(config_id="42", limit=1, offset=3)
    assert json.loads(result.stdout)["data"] == {
        "studies": [STUDY.model_dump(mode="json")],
        "page": {"offset": 3, "limit": 1, "has_more": True},
    }


@pytest.mark.parametrize("action", ["get", "status"])
def test_snapshot_reads_exact_target(client: MagicMock, action: str) -> None:
    read = getattr(client.return_value.__enter__.return_value.studies, action)
    read.return_value = STUDY
    result = runner.invoke(app, ["study", action, STUDY_ID, *CONFIG, "--output", "text"])
    assert result.exit_code == 0, result.output
    read.assert_called_once_with(config_id="42", study_id=STUDY_ID)
    assert result.stdout == f"{STUDY_ID}\tRUNNING\t{NOW.isoformat()}\n"


def test_wait_timeout_does_not_stop_study(client: MagicMock) -> None:
    service = client.return_value.__enter__.return_value.studies
    service.wait.side_effect = StudyTimeoutError("Study timed out.")
    result = runner.invoke(
        app, ["study", "wait", STUDY_ID, *CONFIG, "--timeout", "60", "--interval", "3"]
    )
    assert result.exit_code == 6
    assert json.loads(result.stdout)["error"]["code"] == "STUDY_TIMEOUT"
    service.wait.assert_called_once_with(config_id="42", study_id=STUDY_ID, timeout=60, interval=3)
    service.stop.assert_not_called()


def test_stop_reports_request_only(client: MagicMock) -> None:
    result = runner.invoke(app, ["study", "stop", STUDY_ID, *CONFIG, "--yes"])
    assert result.exit_code == 0, result.output
    client.return_value.__enter__.return_value.studies.stop.assert_called_once_with(
        config_id="42", study_id=STUDY_ID
    )
    assert json.loads(result.stdout)["data"] == {
        "config_id": "42",
        "study_id": STUDY_ID,
        "stop_requested": True,
    }


def test_plural_help_and_usage_keep_the_canonical_path(client: MagicMock) -> None:
    help_page = runner.invoke(app, ["help", "studies", "start"])
    assert help_page.exit_code == 0
    assert "dicehub study start" in help_page.stdout
    result = runner.invoke(app, ["studies", "start", "--stage", "--output", "json"])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "dicehub study start --help" in result.stderr
    client.assert_not_called()
