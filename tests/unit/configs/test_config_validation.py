from __future__ import annotations

import io

import pytest
from pydantic import ValidationError

from dicehub import (
    Client,
    ConfigContentArea,
    ConfigurationError,
    ConfigValueUpdate,
)
from dicehub.configs._validation import validated_config_value_updates
from tests.unit._validation import LIST_FIELDS, reject_fields


def test_list_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(subtests, api_client.configs.list, {**LIST_FIELDS, "app_id": "01"}, app_id="101")


def test_get_rejects_invalid_config_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.get(config_id="01")


def test_delete_rejects_invalid_config_id(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.delete(config_id="01")


def test_create_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    reject_fields(
        subtests,
        api_client.configs.create,
        {
            "app_id": "01",
            "source_config_id": "01",
            "name": "bad\nname",
            "description": "bad\0description",
        },
        app_id="101",
    )


def test_update_requires_a_change(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.update(config_id="301")


def test_update_validates_inputs_before_transport(
    api_client: Client, subtests: pytest.Subtests
) -> None:
    with pytest.raises(ConfigurationError, match="Config id is invalid"):
        api_client.configs.update(config_id="01", name="Valid name")
    reject_fields(
        subtests,
        api_client.configs.update,
        {"name": "", "description": "bad\0description"},
        config_id="301",
    )


@pytest.mark.parametrize(
    "path",
    ["/absolute", "trailing/", "../escape", "a/./b", "a//b", "back\\slash"],
)
def test_content_operations_reject_unsafe_paths(api_client: Client, path: str) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.get_text(config_id="301", path=path)


def test_content_list_rejects_untyped_area_and_recursive_flag(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.list_content(
            config_id="301",
            area="TEXTS",  # type: ignore[arg-type]
        )
    with pytest.raises(ConfigurationError):
        api_client.configs.list_content(
            config_id="301",
            area=ConfigContentArea.TEXTS,
            recursive=1,  # type: ignore[arg-type]
        )


def test_text_write_rejects_content_larger_than_two_mib(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.set_text(
            config_id="301",
            path="input.yaml",
            content="x" * (2 * 1024 * 1024 + 1),
        )


def test_text_write_rejects_unpaired_surrogate(api_client: Client) -> None:
    with pytest.raises(ConfigurationError, match="valid UTF-8"):
        api_client.configs.set_text(
            config_id="301",
            path="input.yaml",
            content="\ud800",
        )


def test_file_operations_validate_streams_and_limits_before_http(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.upload_file(
            config_id="301",
            path="mesh.bin",
            source=object(),  # type: ignore[arg-type]
        )
    with pytest.raises(ConfigurationError):
        api_client.configs.download_file(
            config_id="301",
            path="mesh.bin",
            destination=object(),  # type: ignore[arg-type]
        )
    with pytest.raises(ConfigurationError, match="Config file limit"):
        api_client.configs.upload_file(
            config_id="301",
            path="mesh.bin",
            source=io.BytesIO(b"mesh"),
            max_bytes=0,
        )


def test_config_value_update_is_strict_frozen_and_allows_yaml_slash_keys() -> None:
    update = ConfigValueUpdate(path=("root", "key/with/slashes"), value=1.5)

    assert update.path == ("root", "key/with/slashes")
    assert update.value == 1.5
    with pytest.raises(ValidationError):
        update.value = 2.0


@pytest.mark.parametrize(
    "path",
    [(), ("a", ""), ("a", "x" * 256), ("a\nb",)],
)
def test_config_value_update_rejects_invalid_segment_paths(path: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError):
        ConfigValueUpdate(path=path, value=None)


def test_config_value_update_rejects_path_over_utf8_byte_limit() -> None:
    with pytest.raises(ValidationError):
        ConfigValueUpdate(path=("\u00e9" * 255, "\u00e9" * 255, "\u00e9" * 2), value=None)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), [], {}])
def test_config_value_update_rejects_non_scalar_or_non_finite_values(value: object) -> None:
    with pytest.raises(ValidationError):
        ConfigValueUpdate(path=("settings",), value=value)  # type: ignore[arg-type]


def test_config_value_update_rejects_unpaired_surrogate() -> None:
    with pytest.raises(ValidationError):
        ConfigValueUpdate(path=("settings",), value="\ud800")


@pytest.mark.parametrize("path", ["solver/control.yml", "../control.yaml"])
def test_set_values_rejects_invalid_yaml_paths_before_http(api_client: Client, path: str) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.set_values(
            config_id="301",
            path=path,
            updates=(ConfigValueUpdate(path=("settings",), value=1),),
        )


@pytest.mark.parametrize(
    "updates",
    [
        (),
        (ConfigValueUpdate(path=("settings",), value=1),) * 2,
        (ConfigValueUpdate(path=("settings",), value=1), {"path": ("other",)}),
        tuple(ConfigValueUpdate(path=(str(index),), value=index) for index in range(101)),
    ],
)
def test_set_values_rejects_invalid_update_batches_before_http(
    api_client: Client, updates: object
) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.set_values(
            config_id="301",
            path="solver/control.yaml",
            updates=updates,  # type: ignore[arg-type]
        )


def test_set_values_rejects_unbounded_string_batch_before_http(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.set_values(
            config_id="301",
            path="solver/control.yaml",
            updates=(ConfigValueUpdate(path=("settings",), value="x" * (2 * 1024 * 1024 + 1)),),
        )


def test_set_values_rejects_serialized_batch_over_limit_before_http(api_client: Client) -> None:
    with pytest.raises(ConfigurationError):
        api_client.configs.set_values(
            config_id="301",
            path="solver/control.yaml",
            updates=(ConfigValueUpdate(path=("settings",), value="x" * (2 * 1024 * 1024)),),
        )


def test_set_values_measures_serialized_batch_as_utf8() -> None:
    update = ConfigValueUpdate(path=("settings",), value="é" * 350_000)

    assert validated_config_value_updates((update,)) == [
        {"path": ["settings"], "value": "é" * 350_000}
    ]
