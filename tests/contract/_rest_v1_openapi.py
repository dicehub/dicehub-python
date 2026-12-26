"""REST v1 rules for the SDK reads, taken from the OpenAPI document of dicehub.

To refresh the committed extract, save `/api/v1/openapi.json` from a dicehub server and run:

    python -m tests.contract._rest_v1_openapi openapi.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import httpx

from dicehub._rest_reads import REST_READS

_EXTRACT = Path(__file__).with_name("rest_v1_openapi.json")
_LIST_RULES = {"items", "maxItems", "minItems", "type", "uniqueItems"}
_TEXT_RULES = {"enum", "maxLength", "maximum", "minLength", "minimum", "not", "pattern", "type"}
_NOT_CHECKED = {"default", "description", "format"}


def extract(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the parameter rules and one response example for each route in use."""
    assert document["servers"][0]["url"] == "/api/v1"
    parameters: dict[str, Any] = {}
    examples: dict[str, Any] = {}
    for path in sorted({read.path for read in REST_READS.values()}):
        operation = document["paths"][f"/{path}"]["get"]
        for parameter in operation.get("parameters", []):
            schema = {k: v for k, v in parameter["schema"].items() if k not in _NOT_CHECKED}
            values = schema.get("items", schema)
            assert schema.keys() <= (_LIST_RULES if schema["type"] == "array" else _TEXT_RULES)
            assert values.keys() <= _TEXT_RULES
            parameters[f"{path}?{parameter['name']}"] = {
                "in": parameter["in"],
                "required": parameter.get("required", False),
                "schema": schema,
            }
        media = operation["responses"]["200"]["content"]["application/json"]
        examples[path] = (
            media["example"]
            if "example" in media
            else next(iter(media["examples"].values()))["value"]
        )
    return {"examples": examples, "parameters": parameters}


def committed_extract() -> dict[str, dict[str, Any]]:
    contract: dict[str, dict[str, Any]] = json.loads(_EXTRACT.read_text(encoding="utf-8"))
    return contract


def checked_request(
    request: httpx.Request, contract: dict[str, dict[str, Any]]
) -> tuple[str, dict[str, list[str]]]:
    """Return the documented path and all arguments of a valid REST read.

    The server ignores unknown query parameters, so a wrong name must fail here.
    """
    path, arguments = _documented_path(request, contract["examples"])
    assert request.method == "GET"
    for name in request.url.params:
        assert name not in arguments
        arguments[name] = request.url.params.get_list(name)
    rules = {
        key.partition("?")[2]: rule
        for key, rule in contract["parameters"].items()
        if key.partition("?")[0] == path
    }
    assert arguments.keys() <= rules.keys(), f"Unknown parameter for {path}"
    for name, rule in rules.items():
        if name in arguments:
            assert _allowed(rule["schema"], arguments[name]), f"Invalid {name} for {path}"
        else:
            assert not rule["required"], f"Missing {name} for {path}"
    return path, arguments


def _documented_path(
    request: httpx.Request, paths: dict[str, Any]
) -> tuple[str, dict[str, list[str]]]:
    # A fixed path such as `projects/by-route` wins over `projects/{projectId}`.
    for path in sorted(paths, key=lambda item: item.count("{")):
        pattern = re.sub(r"\\{(\w+)\\}", r"(?P<\1>[^/]+)", re.escape(f"/api/v1/{path}"))
        if match := re.fullmatch(pattern, request.url.path):
            return path, {name: [value] for name, value in match.groupdict().items()}
    raise AssertionError(f"No documented route for {request.url.path}")


def _allowed(schema: dict[str, Any], values: list[str]) -> bool:
    if schema["type"] != "array":
        return len(values) == 1 and _text_allowed(schema, values[0])
    return (
        schema.get("minItems", 0) <= len(values) <= schema.get("maxItems", len(values))
        and (len(set(values)) == len(values) or not schema.get("uniqueItems", False))
        and all(_text_allowed(schema["items"], value) for value in values)
    )


def _text_allowed(schema: dict[str, Any], value: str) -> bool:
    if schema["type"] == "boolean":
        return value in {"true", "false"}
    if schema["type"] == "integer":
        return (
            re.fullmatch(r"0|[1-9][0-9]*", value) is not None
            and schema["minimum"] <= int(value) <= schema["maximum"]
        )
    return (
        value in schema.get("enum", [value])
        and schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", len(value))
        and re.search(schema.get("pattern", ""), value) is not None
        and ("not" not in schema or re.search(schema["not"]["pattern"], value) is None)
    )


def main() -> None:
    contract = extract(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    sections = []
    for name, entries in contract.items():
        lines = [f"    {json.dumps(key)}: {json.dumps(value)}" for key, value in entries.items()]
        sections.append(f"  {json.dumps(name)}: {{\n" + ",\n".join(lines) + "\n  }")
    _EXTRACT.write_text("{\n" + ",\n".join(sections) + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
