from __future__ import annotations

from datetime import datetime, timedelta

from .models import (
    ConstantTemperature,
    Payload,
    Scenario,
    TemperatureSeries,
)
from .results import SimulationResult, TimelineRecord


def _temperature_at(scenario: Scenario, timestamp: datetime) -> float:
    source = scenario.platform.temperature
    if isinstance(source, ConstantTemperature):
        return source.temperature_c

    if not isinstance(source, TemperatureSeries):
        raise TypeError("unsupported temperature source")

    observations = list(zip(source.timestamps, source.temperature_c, strict=True))
    if timestamp <= observations[0][0]:
        return observations[0][1]
    if timestamp >= observations[-1][0]:
        return observations[-1][1]

    for (left_timestamp, left_temperature), (
        right_timestamp,
        right_temperature,
    ) in zip(observations, observations[1:], strict=True):
        if timestamp <= right_timestamp:
            span = (right_timestamp - left_timestamp).total_seconds()
            fraction = (timestamp - left_timestamp).total_seconds() / span
            return left_temperature + (right_temperature - left_temperature) * fraction

    return observations[-1][1]


def _temperature_multiplier(battery_curve: dict[float, float], temperature_c: float) -> float:
    points = sorted(battery_curve.items())
    if temperature_c <= points[0][0]:
        return points[0][1]
    if temperature_c >= points[-1][0]:
        return points[-1][1]

    for (left_temperature, left_multiplier), (
        right_temperature,
        right_multiplier,
    ) in zip(points, points[1:], strict=True):
        if temperature_c <= right_temperature:
            span = right_temperature - left_temperature
            fraction = (temperature_c - left_temperature) / span
            return left_multiplier + (right_multiplier - left_multiplier) * fraction

    return points[-1][1]


def _overlap_seconds(
    step_start: timedelta,
    step_end: timedelta,
    phase_start: timedelta,
    phase_end: timedelta,
) -> float:
    overlap_start = max(step_start, phase_start)
    overlap_end = min(step_end, phase_end)
    if overlap_end <= overlap_start:
        return 0.0
    return (overlap_end - overlap_start).total_seconds()


def _payload_step(
    payload: Payload,
    cycle_start: datetime,
    step_start: datetime,
    step_end: datetime,
    seen_active_cycles: set[tuple[str, int]],
) -> tuple[float, float, dict[str, str]]:
    schedule = payload.schedule
    step_start_offset = step_start - cycle_start
    step_end_offset = step_end - cycle_start

    cycle_number = int(step_start_offset // schedule.interval)
    cycle_start_offset = timedelta(seconds=cycle_number * schedule.interval.total_seconds())
    startup_end_offset = cycle_start_offset + schedule.startup_duration
    active_end_offset = startup_end_offset + schedule.active_duration

    startup_seconds = _overlap_seconds(
        step_start_offset,
        step_end_offset,
        cycle_start_offset,
        startup_end_offset,
    )
    active_seconds = _overlap_seconds(
        step_start_offset,
        step_end_offset,
        startup_end_offset,
        active_end_offset,
    )
    idle_seconds = _overlap_seconds(
        step_start_offset,
        step_end_offset,
        active_end_offset,
        cycle_start_offset + schedule.interval,
    )

    step_seconds = (step_end - step_start).total_seconds()
    covered_seconds = startup_seconds + active_seconds + idle_seconds
    if covered_seconds < step_seconds:
        next_cycle_start = cycle_start_offset + schedule.interval
        next_idle_seconds = _overlap_seconds(
            step_start_offset,
            step_end_offset,
            next_cycle_start,
            next_cycle_start + schedule.interval,
        )
        idle_seconds += next_idle_seconds

    weighted_current = 0.0
    data_mb = 0.0
    state_seconds: dict[str, float] = {}
    phases = (
        (schedule.startup_state, startup_seconds),
        (schedule.active_state, active_seconds),
        (schedule.idle_state, idle_seconds),
    )
    for state_name, seconds in phases:
        if seconds <= 0:
            continue
        state = payload.states[state_name]
        weighted_current += state.current_a * seconds / step_seconds
        state_seconds[state_name] = state_seconds.get(state_name, 0.0) + seconds
        data_mb += state.data_mb_per_s * seconds

    if active_seconds > 0:
        active_state = payload.states[schedule.active_state]
        key = (payload.name, cycle_number)
        if key not in seen_active_cycles:
            seen_active_cycles.add(key)
            data_mb += active_state.data_mb_per_sample

    dominant_state = max(
        state_seconds,
        key=lambda state_name: state_seconds[state_name],
    )
    return weighted_current, data_mb, {payload.name: dominant_state}


def simulate(scenario: Scenario) -> SimulationResult:
    effective_recovery = scenario.scheduled_recovery + timedelta(days=scenario.recovery_delay_days)
    initial_temperature = _temperature_at(scenario, scenario.deployment)
    initial_multiplier = _temperature_multiplier(
        scenario.battery.temperature_derating,
        initial_temperature,
    )
    usable_capacity_wh = (
        scenario.battery.capacity_ah * scenario.battery.nominal_voltage_v * initial_multiplier
    )
    nominal_capacity_wh = scenario.battery.capacity_ah * scenario.battery.nominal_voltage_v
    battery_remaining_wh = usable_capacity_wh
    storage_remaining_mb = scenario.storage.capacity_mb
    storage_used_mb = 0.0
    storage_discarded_mb = 0.0

    seen_cycle_totals: set[tuple[str, int]] = set()
    average_current_a = 0.0
    data_per_hour_mb = 0.0
    for payload in scenario.payloads:
        if payload.schedule.interval <= timedelta(0):
            continue
        interval_seconds = payload.schedule.interval.total_seconds()
        cycle_cursor = timedelta(0)
        payload_data_mb = 0.0
        payload_energy_wh = 0.0
        while cycle_cursor < payload.schedule.interval:
            step_duration = min(
                scenario.time_step,
                payload.schedule.interval - cycle_cursor,
            )
            step_start = scenario.deployment + cycle_cursor
            step_end = step_start + step_duration
            payload_current, payload_data, _ = _payload_step(
                payload,
                scenario.deployment,
                step_start,
                step_end,
                seen_cycle_totals,
            )
            payload_energy_wh += (
                scenario.battery.nominal_voltage_v
                * payload_current
                * (step_duration.total_seconds() / 3600.0)
            )
            payload_data_mb += payload_data
            cycle_cursor += step_duration
        average_current_a += payload_energy_wh / (
            scenario.battery.nominal_voltage_v * (interval_seconds / 3600.0)
        )
        data_per_hour_mb += payload_data_mb / (interval_seconds / 3600.0)

    battery_loss_per_hour_wh = (
        scenario.battery.nominal_voltage_v * average_current_a
        + usable_capacity_wh * scenario.battery.self_discharge_per_day / 24.0
    )
    predicted_battery_hours = (
        usable_capacity_wh / battery_loss_per_hour_wh
        if battery_loss_per_hour_wh > 0
        else float("inf")
    )
    predicted_storage_hours = (
        float("inf")
        if scenario.storage.discard_overflow
        else scenario.storage.capacity_mb / data_per_hour_mb
        if data_per_hour_mb > 0
        else float("inf")
    )

    upper_horizon = effective_recovery
    finite_exhaustion_hours = min(predicted_battery_hours, predicted_storage_hours)
    if finite_exhaustion_hours != float("inf"):
        predicted_exhaustion = scenario.deployment + timedelta(hours=finite_exhaustion_hours)
        upper_horizon = max(upper_horizon, predicted_exhaustion)

    timeline: list[TimelineRecord] = []
    battery_exhaustion: datetime | None = None
    storage_exhaustion: datetime | None = None
    seen_active_cycles: set[tuple[str, int]] = set()
    first_limiting_resource: str | None = None

    timestamp = scenario.deployment
    while timestamp < upper_horizon:
        step_start = timestamp
        step_end = timestamp + scenario.time_step
        if step_end > upper_horizon:
            step_end = upper_horizon
        elapsed_hours = (step_end - step_start).total_seconds() / 3600.0
        temperature = _temperature_at(scenario, step_start)
        temperature_capacity_wh = nominal_capacity_wh * _temperature_multiplier(
            scenario.battery.temperature_derating,
            temperature,
        )
        battery_remaining_wh = min(battery_remaining_wh, temperature_capacity_wh)

        payload_states: dict[str, str] = {}
        weighted_current = 0.0
        data_produced_mb = 0.0
        for payload in scenario.payloads:
            payload_current, payload_data, payload_state = _payload_step(
                payload,
                scenario.deployment,
                step_start,
                step_end,
                seen_active_cycles,
            )
            weighted_current += payload_current
            data_produced_mb += payload_data
            payload_states.update(payload_state)

        energy_wh = scenario.battery.nominal_voltage_v * weighted_current * elapsed_hours
        battery_remaining_wh -= energy_wh

        if scenario.battery.self_discharge_per_day > 0:
            self_discharge_fraction = scenario.battery.self_discharge_per_day * elapsed_hours / 24.0
            battery_remaining_wh -= usable_capacity_wh * self_discharge_fraction

        battery_remaining_wh = max(0.0, battery_remaining_wh)
        battery_percent = (
            battery_remaining_wh / usable_capacity_wh * 100.0 if usable_capacity_wh > 0 else 0.0
        )

        if not scenario.storage.discard_overflow:
            accepted_data_mb = min(
                data_produced_mb,
                max(0.0, scenario.storage.capacity_mb - storage_used_mb),
            )
        else:
            accepted_data_mb = min(
                data_produced_mb,
                max(0.0, scenario.storage.capacity_mb - storage_used_mb),
            )
        storage_used_mb += accepted_data_mb
        storage_remaining_mb = scenario.storage.capacity_mb - storage_used_mb
        storage_remaining_mb = max(0.0, storage_remaining_mb)
        storage_remaining_percent = storage_remaining_mb / scenario.storage.capacity_mb * 100.0

        if scenario.storage.discard_overflow:
            storage_discarded_mb += max(0.0, data_produced_mb - accepted_data_mb)

        battery_hit = battery_remaining_wh <= 0.0
        storage_hit = not scenario.storage.discard_overflow and storage_remaining_mb <= 0.0
        if battery_hit and battery_exhaustion is None:
            battery_exhaustion = step_end
        if storage_hit and storage_exhaustion is None:
            storage_exhaustion = step_end

        if first_limiting_resource is None:
            if battery_hit:
                first_limiting_resource = "battery"
            elif storage_hit:
                first_limiting_resource = "storage"

        recovery_marker = step_end >= effective_recovery and step_start < effective_recovery
        power_w = scenario.battery.nominal_voltage_v * weighted_current
        timeline.append(
            TimelineRecord(
                timestamp=step_end,
                battery_remaining_wh=battery_remaining_wh,
                battery_remaining_percent=battery_percent,
                storage_remaining_mb=storage_remaining_mb,
                storage_used_mb=storage_used_mb,
                storage_remaining_percent=storage_remaining_percent,
                power_w=power_w,
                temperature_c=temperature,
                payload_state=payload_states,
                data_produced_mb=accepted_data_mb,
                battery_exhaustion=battery_hit,
                storage_exhaustion=storage_hit,
                recovery_marker=recovery_marker,
            )
        )

        if battery_hit or storage_hit:
            break
        timestamp = step_end

    if not timeline:
        recovery_marker_timeline = 0.0
    else:
        final_timestamp = timeline[-1].timestamp
        recovery_marker_timeline = (final_timestamp - effective_recovery).total_seconds() / 86400.0

    exhaustion = battery_exhaustion or storage_exhaustion
    if exhaustion is not None:
        recovery_margin_days = (exhaustion - effective_recovery).total_seconds() / 86400.0
    else:
        recovery_margin_days = recovery_marker_timeline

    battery_survives_recovery = (
        battery_exhaustion is None or battery_exhaustion > effective_recovery
    )
    storage_survives_recovery = (
        storage_exhaustion is None or storage_exhaustion > effective_recovery
    )
    survives_recovery = battery_survives_recovery and storage_survives_recovery

    return SimulationResult(
        scenario_name=scenario.name,
        deployment=scenario.deployment,
        scheduled_recovery=scenario.scheduled_recovery,
        effective_recovery=effective_recovery,
        timeline=timeline,
        first_limiting_resource=first_limiting_resource,
        battery_exhaustion=battery_exhaustion,
        storage_exhaustion=storage_exhaustion,
        usable_capacity_wh=usable_capacity_wh,
        storage_discarded_mb=storage_discarded_mb,
        recovery_margin_days=recovery_margin_days,
        survives_recovery=survives_recovery,
        metadata={
            "temperature_interpolation": "linear",
            "temperature_extrapolation": "nearest observation",
            "temperature_derating_policy": (
                "applied at each step start; cooling can reduce remaining capacity, "
                "warming does not restore it"
            ),
            "storage_overflow_policy": (
                "discard overflow" if scenario.storage.discard_overflow else "stop at capacity"
            ),
            "storage_discarded_mb": storage_discarded_mb,
        },
    )
