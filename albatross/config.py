from __future__ import annotations

import json
import math
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

from .models import (
    Battery,
    ConstantTemperature,
    FixedMooring,
    IntervalSchedule,
    Payload,
    PayloadState,
    Scenario,
    ScenarioValidationError,
    Storage,
    TemperatureSeries,
)

_DURATION_PATTERN = re.compile(
    r"^(?P<number>(?:\d+(?:\.\d*)?|\.\d+))(?P<unit>ms|s|m|h|d)$"
)


class _UniqueKeyLoader(yaml.SafeLoader):  # type: ignore[misc]
    pass


def _construct_unique_mapping(
    loader: _UniqueKeyLoader,
    node: yaml.MappingNode,
    deep: bool = False,
) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise ScenarioValidationError(
                "config",
                "CONFIG_DUPLICATE_KEY",
                "mapping contains an invalid key",
            ) from exc
        if duplicate:
            raise ScenarioValidationError(
                "config",
                "CONFIG_DUPLICATE_KEY",
                f"duplicate key {key!s}",
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)


def parse_duration(value: Any, field_name: str) -> timedelta:
    if isinstance(value, timedelta):
        return value
    if not isinstance(value, str):
        raise ScenarioValidationError(
            field_name,
            "CONFIG_DURATION_INVALID",
            "duration must be an ISO-like string such as 1h",
        )
    match = _DURATION_PATTERN.fullmatch(value)
    if match is None:
        raise ScenarioValidationError(
            field_name,
            "CONFIG_DURATION_INVALID",
            "duration must use Nms, Ns, Nm, Nh, or Nd",
        )
    number = float(match.group("number"))
    unit = match.group("unit")
    if not math.isfinite(number):
        raise ScenarioValidationError(
            field_name,
            "CONFIG_DURATION_INVALID",
            "duration must be finite",
        )
    factors = {
        "ms": 0.001,
        "s": 1.0,
        "m": 60.0,
        "h": 3600.0,
        "d": 86400.0,
    }
    return timedelta(seconds=number * factors[unit])


def parse_timestamp(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str):
        raise ScenarioValidationError(
            field_name,
            "CONFIG_TYPE_INVALID",
            "timestamp must be an ISO-8601 string",
        )
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ScenarioValidationError(
            field_name,
            "CONFIG_TIMESTAMP_INVALID",
            "timestamp must be valid ISO-8601",
        ) from exc
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ScenarioValidationError(
            field_name,
            "SCENARIO_TIMESTAMP_NAIVE",
            "timestamp must include timezone information",
        )
    return timestamp


def _reject_unknown(
    mapping: dict[str, Any],
    allowed: set[str],
    field_name: str,
) -> None:
    unknown = sorted(set(mapping).difference(allowed))
    if unknown:
        unknown_field = f"{field_name}.{unknown[0]}" if field_name else unknown[0]
        raise ScenarioValidationError(
            unknown_field,
            "CONFIG_UNKNOWN_FIELD",
            f"unknown field {unknown[0]!r}",
        )


def _require_mapping(value: Any, field_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ScenarioValidationError(
            field_name,
            "CONFIG_TYPE_INVALID",
            "must be a mapping",
        )
    return value


def _number(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioValidationError(
            field_name,
            "CONFIG_TYPE_INVALID",
            "must be a number",
        )
    number = float(value)
    if not math.isfinite(number):
        raise ScenarioValidationError(
            field_name,
            "CONFIG_NUMBER_NOT_FINITE",
            "must be finite",
        )
    return number


def _boolean(value: Any, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise ScenarioValidationError(
            field_name,
            "CONFIG_TYPE_INVALID",
            "must be a boolean",
        )
    return value


def _parse_temperature(value: Any, field_name: str) -> ConstantTemperature | TemperatureSeries:
    temperature = _require_mapping(value, field_name)
    temperature_type = temperature.get("type")
    if temperature_type == "constant":
        _reject_unknown(temperature, {"type", "temperature_c"}, field_name)
        if "temperature_c" not in temperature:
            raise ScenarioValidationError(
                f"{field_name}.temperature_c",
                "CONFIG_MISSING_FIELD",
                "required field is missing",
            )
        return ConstantTemperature(
            temperature_c=_number(
                temperature["temperature_c"],
                f"{field_name}.temperature_c",
            )
        )
    if temperature_type == "series":
        _reject_unknown(temperature, {"type", "timestamps", "temperature_c"}, field_name)
        if "timestamps" not in temperature or "temperature_c" not in temperature:
            raise ScenarioValidationError(
                field_name,
                "CONFIG_MISSING_FIELD",
                "series temperature requires timestamps and temperature_c",
            )
        timestamps_value = temperature["timestamps"]
        temperatures_value = temperature["temperature_c"]
        if not isinstance(timestamps_value, list) or not isinstance(
            temperatures_value, list
        ):
            raise ScenarioValidationError(
                field_name,
                "CONFIG_TYPE_INVALID",
                "timestamps and temperature_c must be lists",
            )
        timestamps = [
            parse_timestamp(timestamp, f"{field_name}.timestamps[{index}]")
            for index, timestamp in enumerate(timestamps_value)
        ]
        temperatures = [
            _number(value, f"{field_name}.temperature_c[{index}]")
            for index, value in enumerate(temperatures_value)
        ]
        return TemperatureSeries(
            timestamps=timestamps,
            temperature_c=temperatures,
        )
    raise ScenarioValidationError(
        f"{field_name}.type",
        "CONFIG_UNKNOWN_FIELD",
        "temperature type must be 'constant' or 'series'",
    )


def _parse_payload_state(value: Any, field_name: str) -> PayloadState:
    state = _require_mapping(value, field_name)
    _reject_unknown(
        state,
        {"current_a", "data_mb_per_s", "data_mb_per_sample", "combine_data"},
        field_name,
    )
    if "current_a" not in state:
        raise ScenarioValidationError(
            f"{field_name}.current_a",
            "CONFIG_MISSING_FIELD",
            "required field is missing",
        )
    return PayloadState(
        current_a=_number(state["current_a"], f"{field_name}.current_a"),
        data_mb_per_s=_number(
            state.get("data_mb_per_s", 0.0),
            f"{field_name}.data_mb_per_s",
        ),
        data_mb_per_sample=_number(
            state.get("data_mb_per_sample", 0.0),
            f"{field_name}.data_mb_per_sample",
        ),
        combine_data=_boolean(
            state.get("combine_data", False),
            f"{field_name}.combine_data",
        ),
    )


def _parse_payload(value: Any, field_name: str) -> Payload:
    payload = _require_mapping(value, field_name)
    _reject_unknown(payload, {"name", "states", "schedule"}, field_name)
    for required in ("name", "states", "schedule"):
        if required not in payload:
            raise ScenarioValidationError(
                f"{field_name}.{required}",
                "CONFIG_MISSING_FIELD",
                "required field is missing",
            )
    if not isinstance(payload["name"], str):
        raise ScenarioValidationError(
            f"{field_name}.name",
            "CONFIG_TYPE_INVALID",
            "must be a string",
        )

    states_value = _require_mapping(payload["states"], f"{field_name}.states")
    states = {
        state_name: _parse_payload_state(
            state_value,
            f"{field_name}.states.{state_name}",
        )
        for state_name, state_value in states_value.items()
        if isinstance(state_name, str)
    }
    if len(states) != len(states_value):
        raise ScenarioValidationError(
            f"{field_name}.states",
            "CONFIG_TYPE_INVALID",
            "payload state names must be strings",
        )

    schedule_value = _require_mapping(
        payload["schedule"],
        f"{field_name}.schedule",
    )
    _reject_unknown(
        schedule_value,
        {
            "interval",
            "startup_duration",
            "active_duration",
            "startup_state",
            "active_state",
            "idle_state",
        },
        f"{field_name}.schedule",
    )
    for required in ("interval", "active_duration"):
        if required not in schedule_value:
            raise ScenarioValidationError(
                f"{field_name}.schedule.{required}",
                "CONFIG_MISSING_FIELD",
                "required field is missing",
            )
    schedule = IntervalSchedule(
        interval=parse_duration(
            schedule_value["interval"],
            f"{field_name}.schedule.interval",
        ),
        startup_duration=parse_duration(
            schedule_value.get("startup_duration", "0m"),
            f"{field_name}.schedule.startup_duration",
        ),
        active_duration=parse_duration(
            schedule_value["active_duration"],
            f"{field_name}.schedule.active_duration",
        ),
        startup_state=schedule_value.get("startup_state", "startup"),
        active_state=schedule_value.get("active_state", "active"),
        idle_state=schedule_value.get("idle_state", "idle"),
    )
    return Payload(
        name=payload["name"],
        states=states,
        schedule=schedule,
    )


def _from_mapping(mapping: dict[str, Any]) -> Scenario:
    _reject_unknown(
        mapping,
        {
            "name",
            "deployment",
            "scheduled_recovery",
            "recovery_delay_days",
            "time_step",
            "platform",
            "battery",
            "storage",
            "payloads",
        },
        "",
    )
    for required in (
        "name",
        "deployment",
        "scheduled_recovery",
        "time_step",
        "platform",
        "battery",
        "storage",
        "payloads",
    ):
        if required not in mapping:
            raise ScenarioValidationError(
                required,
                "CONFIG_MISSING_FIELD",
                "required field is missing",
            )

    platform_value = _require_mapping(mapping["platform"], "platform")
    _reject_unknown(platform_value, {"type", "temperature"}, "platform")
    if platform_value.get("type") != "fixed_mooring":
        raise ScenarioValidationError(
            "platform.type",
            "CONFIG_UNKNOWN_FIELD",
            "platform type must be 'fixed_mooring'",
        )
    if "temperature" not in platform_value:
        raise ScenarioValidationError(
            "platform.temperature",
            "CONFIG_MISSING_FIELD",
            "required field is missing",
        )
    platform = FixedMooring(
        temperature=_parse_temperature(
            platform_value["temperature"],
            "platform.temperature",
        )
    )

    battery_value = _require_mapping(mapping["battery"], "battery")
    _reject_unknown(
        battery_value,
        {
            "capacity_ah",
            "nominal_voltage_v",
            "temperature_derating",
            "self_discharge_per_day",
        },
        "battery",
    )
    for required in ("capacity_ah", "nominal_voltage_v", "temperature_derating"):
        if required not in battery_value:
            raise ScenarioValidationError(
                f"battery.{required}",
                "CONFIG_MISSING_FIELD",
                "required field is missing",
            )
    derating_value = _require_mapping(
        battery_value["temperature_derating"],
        "battery.temperature_derating",
    )
    derating: dict[float, float] = {}
    for raw_temperature, raw_multiplier in derating_value.items():
        try:
            temperature = float(raw_temperature)
        except (TypeError, ValueError) as exc:
            raise ScenarioValidationError(
                "battery.temperature_derating",
                "CONFIG_TYPE_INVALID",
                "temperature keys must be numbers",
            ) from exc
        derating[temperature] = _number(
            raw_multiplier,
            f"battery.temperature_derating[{temperature:g}]",
        )
    battery = Battery(
        capacity_ah=_number(
            battery_value["capacity_ah"],
            "battery.capacity_ah",
        ),
        nominal_voltage_v=_number(
            battery_value["nominal_voltage_v"],
            "battery.nominal_voltage_v",
        ),
        temperature_derating=derating,
        self_discharge_per_day=_number(
            battery_value.get("self_discharge_per_day", 0.0),
            "battery.self_discharge_per_day",
        ),
    )

    storage_value = _require_mapping(mapping["storage"], "storage")
    _reject_unknown(
        storage_value,
        {"capacity_mb", "discard_overflow"},
        "storage",
    )
    if "capacity_mb" not in storage_value:
        raise ScenarioValidationError(
            "storage.capacity_mb",
            "CONFIG_MISSING_FIELD",
            "required field is missing",
        )
    storage = Storage(
        capacity_mb=_number(storage_value["capacity_mb"], "storage.capacity_mb"),
        discard_overflow=_boolean(
            storage_value.get("discard_overflow", False),
            "storage.discard_overflow",
        ),
    )

    payload_values = mapping["payloads"]
    if not isinstance(payload_values, list):
        raise ScenarioValidationError(
            "payloads",
            "CONFIG_TYPE_INVALID",
            "must be a list",
        )
    payloads = [
        _parse_payload(payload, f"payloads[{index}]")
        for index, payload in enumerate(payload_values)
    ]

    if not isinstance(mapping["name"], str):
        raise ScenarioValidationError(
            "name",
            "CONFIG_TYPE_INVALID",
            "must be a string",
        )
    return Scenario(
        name=mapping["name"],
        deployment=parse_timestamp(mapping["deployment"], "deployment"),
        scheduled_recovery=parse_timestamp(
            mapping["scheduled_recovery"],
            "scheduled_recovery",
        ),
        recovery_delay_days=_number(
            mapping.get("recovery_delay_days", 0.0),
            "recovery_delay_days",
        ),
        time_step=parse_duration(mapping["time_step"], "time_step"),
        platform=platform,
        battery=battery,
        storage=storage,
        payloads=payloads,
    )


def _json_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ScenarioValidationError(
                "config",
                "CONFIG_DUPLICATE_KEY",
                f"duplicate key {key!r}",
            )
        result[key] = value
    return result


def load_scenarios(path: str | Path) -> list[Scenario]:
    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScenarioValidationError(
            "config.path",
            "CONFIG_FILE_NOT_FOUND",
            str(exc),
        ) from exc

    try:
        if source.suffix.lower() == ".json":
            data = json.loads(text, object_pairs_hook=_json_object_pairs)
        elif source.suffix.lower() in {".yaml", ".yml"}:
            data = yaml.load(text, Loader=_UniqueKeyLoader)
        else:
            raise ScenarioValidationError(
                "config.path",
                "CONFIG_EXTENSION_UNSUPPORTED",
                "file must use .yaml, .yml, or .json",
            )
    except json.JSONDecodeError as exc:
        raise ScenarioValidationError(
            "config",
            "CONFIG_INVALID_SYNTAX",
            f"invalid JSON: {exc.msg}",
        ) from exc
    except yaml.YAMLError as exc:
        raise ScenarioValidationError(
            "config",
            "CONFIG_INVALID_SYNTAX",
            f"invalid YAML: {exc}",
        ) from exc

    if isinstance(data, list):
        if not all(isinstance(item, dict) for item in data):
            raise ScenarioValidationError(
                "config",
                "CONFIG_TYPE_INVALID",
                "scenario list entries must be mappings",
            )
        return [_from_mapping(item) for item in data]
    if not isinstance(data, dict):
        raise ScenarioValidationError(
            "config",
            "CONFIG_TYPE_INVALID",
            "configuration must be a mapping or list of mappings",
        )
    return [_from_mapping(data)]


def load_scenario(path: str | Path) -> Scenario:
    scenarios = load_scenarios(path)
    if len(scenarios) != 1:
        raise ScenarioValidationError(
            "config",
            "CONFIG_TYPE_INVALID",
            "load_scenario requires exactly one scenario",
        )
    return scenarios[0]
