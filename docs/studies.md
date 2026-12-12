---
title: Studies
description: Start and monitor a group of stage runs for a numbered configuration.
read_when:
  - Working with a template that requires a study
  - Handling a STUDY_REQUIRED error
---

# Studies

Use `client.studies` with a numbered configuration on a server that has the study GraphQL API.
The same methods are available on `AsyncClient` with `await`. The experimental REST v2 mode
rejects study operations before sending a request. Single-configuration apps use [runs](runs.md).

## Inspect a study

The API key needs `VIEW_RUN_INFO` for the target configuration. A page contains up to 50
studies. When `has_more` is true, add the number of records to the offset for the next page.

```python
page = client.studies.list(config_id="42", limit=20, offset=0)
for study in page.studies:
    print(study.study_id, study.state)
```

Pass both the configuration ID and study UUID to `get()` or `status()`. Both return a
`Study` with the bootstrap run ID, timestamps, state, stop request flag and stage runs.
Each stage run has a run ID that you can use with `client.runs`.

See the [read-only example](../examples/list_studies.py) and [CLI reference](cli.md).

## Start and stop

A study can start multiple paid runs. The server selects the flows and checks the requested stages
against the template. Use `START_RUN` for start and `STOP_RUN` for stop. A plain run that requires
a study raises `StudyRequiredError`. The SDK never starts the study automatically.

```python
study = client.studies.start(
    config_id="42",
    stages=("meshing", "solving"),
    machine_type_id="LOCAL",
    node_count=1,
    cpu_count=4,
)
result = client.studies.wait(
    config_id="42", study_id=study.study_id, timeout=900, interval=5
)
```

Use one to four distinct stages in order. Other stage names are `meshing-solving`,
`generate-planes` and `post-processing`. The optional `configuration` selects layout `"1"` or
`"2"`. As in dh 0.1.11, `wind_directions` accepts up to 72 distinct whole degrees from 0 to 359.
Pass `source_study_id` to reuse a study when the template supports it.

`wait()` checks the status every 1 to 60 seconds for up to 24 hours. It returns a finished or
stopped study. A failed study raises `StudyFailedError` with the last study in `.study`.
A timeout raises `StudyTimeoutError`. A timeout or local cancellation leaves the study running.

Use `client.studies.stop(config_id="42", study_id=study.study_id)` to request a stop.
Check the state after the request. If a write raises `MutationOutcomeUnknownError`, check
the configuration's studies before deciding whether another request is necessary.
