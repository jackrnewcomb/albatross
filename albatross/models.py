from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class ScenarioValidationError(ValueError):
    field: str
    code: str
    explanation: str

    def __str__(self) -> str:
        return f"{self.field}: {self.explanation} [{self.code}]"


def _finite_number(value: float, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioValidationError(field_name, "CONFIG_TYPE_INVALID", "must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ScenarioValidationError(field_name, "CONFIG_NUMBER_NOT_FINITE", "must be finite")
    return number


@dataclass(frozen=True)
class ConstantTemperature:
    temperature_c: float

    def __post_init__(self) -> None:
        _finite_number(self.temperature_c, "temperature.temperature_c")


@dataclass(frozen=True)
class TemperatureSeries:
    timestamps: list[datetime]
    temperature_c: list[float]

    def __post_init__(self) -> None:
        if len(self.timestamps) != len(self.temperature_c):
            raise ScenarioValidationError(
                "temperature",
                "TEMPERATURE_SERIES_LENGTH_MISMATCH",
                "timestamps and temperature_c must have the same length",
            )
        if not self.timestamps:
            raise ScenarioValidationError(
                "temperature.timestamps",
                "TEMPERATURE_SERIES_EMPTY",
                "must contain at least one observation",
            )

        previous: datetime | None = None
        for index, (timestamp, temperature) in enumerate(
            zip(self.timestamps, self.temperature_c, strict=True)
        ):
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                raise ScenarioValidationError(
                    f"temperature.timestamps[{index}]",
                    "TEMPERATURE_TIMESTAMP_NAIVE",
                    "timestamps must include timezone information",
                )
            if previous is not None and timestamp <= previous:
                raise ScenarioValidationError(
                    "temperature.timestamps",
                    "TEMPERATURE_TIMESTAMPS_DUPLICATE",
                    "timestamps must be unique and ordered",
                )
            previous = timestamp
            _finite_number(temperature, f"temperature.temperature_c[{index}]")


TemperatureSource = ConstantTemperature | TemperatureSeries


@dataclass
class FixedMooring:
    temperature: TemperatureSource

    def __post_init__(self) -> None:
        if not isinstance(self.temperature, (ConstantTemperature, TemperatureSeries)):
            raise ScenarioValidationError(
                "platform.temperature",
                "CONFIG_TYPE_INVALID",
                "must be a ConstantTemperature or TemperatureSeries",
            )


@dataclass(frozen=True)
class Battery:
    capacity_ah: float
    nominal_voltage_v: float
    temperature_derating: dict[float, float] = field(default_factory=dict)
    self_discharge_per_day: float = 0.0

    def __post_init__(self) -> None:
        capacity = _finite_number(self.capacity_ah, "battery.capacity_ah")
        voltage = _finite_number(self.nominal_voltage_v, "battery.nominal_voltage_v")
        discharge = _finite_number(self.self_discharge_per_day, "battery.self_discharge_per_day")
        if capacity <= 0:
            raise ScenarioValidationError(
                "battery.capacity_ah",
                "BATTERY_CAPACITY_NOT_POSITIVE",
                "must be greater than zero",
            )
        if voltage <= 0:
            raise ScenarioValidationError(
                "battery.nominal_voltage_v",
                "BATTERY_VOLTAGE_NOT_POSITIVE",
                "must be greater than zero",
            )
        if discharge < 0:
            raise ScenarioValidationError(
                "battery.self_discharge_per_day",
                "BATTERY_SELF_DISCHARGE_NEGATIVE",
                "must not be negative",
            )
        if not self.temperature_derating:
            raise ScenarioValidationError(
                "battery.temperature_derating",
                "TEMPERATURE_DERATING_EMPTY",
                "must contain at least one temperature point",
            )
        previous: float | None = None
        for raw_temperature, raw_multiplier in self.temperature_derating.items():
            temperature = _finite_number(
                raw_temperature, "battery.temperature_derating.temperature"
            )
            multiplier = _finite_number(
                raw_multiplier,
                f"battery.temperature_derating[{temperature:g}]",
            )
            if multiplier < 0:
                raise ScenarioValidationError(
                    f"battery.temperature_derating[{temperature:g}]",
                    "TEMPERATURE_DERATING_NEGATIVE",
                    "must not be negative",
                )
            if previous is not None and temperature <= previous:
                raise ScenarioValidationError(
                    "battery.temperature_derating",
                    "TEMPERATURE_DERATING_UNORDERED",
                    "temperatures must be unique and ascending",
                )
            previous = temperature


@dataclass(frozen=True)
class Storage:
    capacity_mb: float
    discard_overflow: bool = False

    def __post_init__(self) -> None:
        capacity = _finite_number(self.capacity_mb, "storage.capacity_mb")
        if capacity <= 0:
            raise ScenarioValidationError(
                "storage.capacity_mb",
                "STORAGE_CAPACITY_NOT_POSITIVE",
                "must be greater than zero",
            )
        if not isinstance(self.discard_overflow, bool):
            raise ScenarioValidationError(
                "storage.discard_overflow",
                "CONFIG_TYPE_INVALID",
                "must be a boolean",
            )


@dataclass(frozen=True)
class PayloadState:
    current_a: float
    data_mb_per_s: float = 0.0
    data_mb_per_sample: float = 0.0
    combine_data: bool = False

    def __post_init__(self) -> None:
        current = _finite_number(self.current_a, "payload.state.current_a")
        rate = _finite_number(self.data_mb_per_s, "payload.state.data_mb_per_s")
        sample = _finite_number(self.data_mb_per_sample, "payload.state.data_mb_per_sample")
        if current < 0:
            raise ScenarioValidationError(
                "payload.state.current_a",
                "PAYLOAD_CURRENT_NOT_POSITIVE",
                "must not be negative",
            )
        if rate < 0:
            raise ScenarioValidationError(
                "payload.state.data_mb_per_s",
                "PAYLOAD_DATA_NOT_POSITIVE",
                "must not be negative",
            )
        if sample < 0:
            raise ScenarioValidationError(
                "payload.state.data_mb_per_sample",
                "PAYLOAD_DATA_NOT_POSITIVE",
                "must not be negative",
            )
        if rate > 0 and sample > 0 and not self.combine_data:
            raise ScenarioValidationError(
                "payload.state",
                "PAYLOAD_DATA_MODES_CONFLICT",
                "continuous data and sample data cannot both be positive unless combine_data=True",
            )
        if not isinstance(self.combine_data, bool):
            raise ScenarioValidationError(
                "payload.state.combine_data",
                "CONFIG_TYPE_INVALID",
                "must be a boolean",
            )


@dataclass(frozen=True)
class IntervalSchedule:
    interval: timedelta
    active_duration: timedelta
    startup_duration: timedelta = timedelta(0)
    startup_state: str = "startup"
    active_state: str = "active"
    idle_state: str = "idle"

    def __post_init__(self) -> None:
        if not isinstance(self.interval, timedelta):
            raise ScenarioValidationError(
                "payload.schedule.interval",
                "SCHEDULE_DURATION_INVALID",
                "must be a timedelta",
            )
        if not isinstance(self.startup_duration, timedelta) or not isinstance(
            self.active_duration, timedelta
        ):
            raise ScenarioValidationError(
                "payload.schedule",
                "SCHEDULE_DURATION_INVALID",
                "durations must be timedelta values",
            )
        if self.interval <= timedelta(0):
            raise ScenarioValidationError(
                "payload.schedule.interval",
                "SCHEDULE_DURATION_INVALID",
                "interval must be positive",
            )
        if self.startup_duration < timedelta(0) or self.active_duration < timedelta(0):
            raise ScenarioValidationError(
                "payload.schedule",
                "SCHEDULE_DURATION_INVALID",
                "durations must not be negative",
            )
        if self.startup_duration + self.active_duration > self.interval:
            raise ScenarioValidationError(
                "payload.schedule",
                "SCHEDULE_DURATION_INVALID",
                "startup_duration plus active_duration must not exceed interval",
            )


@dataclass(frozen=True)
class Payload:
    name: str
    states: dict[str, PayloadState]
    schedule: IntervalSchedule

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ScenarioValidationError(
                "payload.name",
                "PAYLOAD_NAME_REQUIRED",
                "must be a non-empty string",
            )
        if not self.states:
            raise ScenarioValidationError(
                "payload.states",
                "PAYLOAD_STATE_MISSING",
                "must define at least one payload state",
            )
        for state_name, state in self.states.items():
            if not isinstance(state_name, str) or not state_name.strip():
                raise ScenarioValidationError(
                    "payload.states",
                    "PAYLOAD_STATE_MISSING",
                    "state names must be non-empty strings",
                )
            if not isinstance(state, PayloadState):
                raise ScenarioValidationError(
                    f"payload.states.{state_name}",
                    "CONFIG_TYPE_INVALID",
                    "must be a PayloadState",
                )

        required_states = {self.schedule.active_state, self.schedule.idle_state}
        if self.schedule.startup_duration > timedelta(0):
            required_states.add(self.schedule.startup_state)
        missing = sorted(required_states.difference(self.states))
        if missing:
            raise ScenarioValidationError(
                "payload.states",
                "PAYLOAD_STATE_MISSING",
                f"missing scheduled state(s): {', '.join(missing)}",
            )


@dataclass(frozen=True)
class Scenario:
    name: str
    deployment: datetime
    scheduled_recovery: datetime
    platform: FixedMooring
    battery: Battery
    storage: Storage
    payloads: list[Payload]
    time_step: timedelta = timedelta(hours=1)
    recovery_delay_days: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ScenarioValidationError(
                "name",
                "SCENARIO_NAME_REQUIRED",
                "must be a non-empty string",
            )
        for timestamp_name, timestamp in (
            ("deployment", self.deployment),
            ("scheduled_recovery", self.scheduled_recovery),
        ):
            if not isinstance(timestamp, datetime):
                raise ScenarioValidationError(
                    timestamp_name,
                    "CONFIG_TYPE_INVALID",
                    "must be a datetime",
                )
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                raise ScenarioValidationError(
                    timestamp_name,
                    "SCENARIO_TIMESTAMP_NAIVE",
                    "must be timezone-aware",
                )
        if self.scheduled_recovery < self.deployment:
            raise ScenarioValidationError(
                "scheduled_recovery",
                "SCENARIO_DEPLOYMENT_AFTER_RECOVERY",
                "scheduled recovery must not precede deployment",
            )
        if not isinstance(self.time_step, timedelta):
            raise ScenarioValidationError(
                "time_step",
                "SCHEDULE_DURATION_INVALID",
                "must be a timedelta",
            )
        if self.time_step < timedelta(seconds=1):
            raise ScenarioValidationError(
                "time_step",
                "TIME_STEP_TOO_SMALL",
                "must be at least one second",
            )

        delay = _finite_number(self.recovery_delay_days, "recovery_delay_days")
        if delay < 0:
            raise ScenarioValidationError(
                "recovery_delay_days",
                "RECOVERY_DELAY_NEGATIVE",
                "must not be negative",
            )

        if not isinstance(self.platform, FixedMooring):
            raise ScenarioValidationError(
                "platform",
                "CONFIG_TYPE_INVALID",
                "must be a FixedMooring",
            )
        if not isinstance(self.battery, Battery):
            raise ScenarioValidationError(
                "battery",
                "CONFIG_TYPE_INVALID",
                "must be a Battery",
            )
        if not isinstance(self.storage, Storage):
            raise ScenarioValidationError(
                "storage",
                "CONFIG_TYPE_INVALID",
                "must be a Storage",
            )
        if not isinstance(self.payloads, list):
            raise ScenarioValidationError(
                "payloads",
                "CONFIG_TYPE_INVALID",
                "must be a list",
            )
        for index, payload in enumerate(self.payloads):
            if not isinstance(payload, Payload):
                raise ScenarioValidationError(
                    f"payloads[{index}]",
                    "CONFIG_TYPE_INVALID",
                    "must be a Payload",
                )
            if payload.schedule.interval < self.time_step:
                raise ScenarioValidationError(
                    f"payloads[{index}].schedule.interval",
                    "SCHEDULE_INTERVAL_TOO_SHORT",
                    "must be at least one time step",
                )

        effective_recovery = self.scheduled_recovery + timedelta(days=delay)
        mission_duration = effective_recovery - self.deployment
        if mission_duration % self.time_step != timedelta(0):
            raise ScenarioValidationError(
                "time_step",
                "TIME_STEP_DOES_NOT_PARTITION_MISSION",
                "must divide the mission timeline cleanly",
            )
