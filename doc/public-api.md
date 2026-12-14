# Public API and Unit Contract

This document defines the v0.1 public API. It establishes the names, units,
result shapes, configuration format, and error behavior that the implementation
and documentation must preserve.

## Stability

The following API is the initial stable surface:

- `albatross.Scenario`
- `albatross.simulate`
- `albatross.load_scenario`
- `albatross.SimulationResult`
- `albatross.ScenarioValidationError`
- `albatross.sweep`
- `albatross.summarize_sweep`
- `albatross.plot_battery`
- `albatross.plot_storage`
- `albatross.plot_recovery_margin`

All names are subject to semantic versioning. The repository should not rename
or silently reinterpret fields marked as stable in this document.

## Canonical Units

Units are explicit in field names and never inferred from magnitudes.
Public objects do not perform implicit unit conversion.

| Quantity | Canonical field suffix or name | Canonical unit |
| --- | --- | --- |
| Time step | `time_step` | Python `timedelta`; ISO-8601 duration in YAML/JSON |
| Timestamp | `timestamp` | timezone-aware Python datetime; ISO-8601 string in YAML/JSON |
| Current | `current_a` | amperes |
| Voltage | `voltage_v` | volts |
| Capacity | `capacity_ah` | amp-hours |
| Energy | `_wh` fields | watt-hours |
| Power | `_w` fields | watts |
| Storage | `_mb` fields | decimal megabytes |
| Temperature | `_c` fields | degrees Celsius |
| Time duration | `_hours`, `_days` fields | hours or days |
| Data rate | `_mb_per_s` | decimal megabytes per second |
| Data per sample | `_mb_per_sample` | decimal megabytes |

Decimal units use SI prefixes: 1 GB = 1000 MB and 1 MB = 1000000 bytes.
This avoids collision with binary KiB/MiB/GiB units.

Users should not need a unit library for v0.1. If a future release adds unit
objects or conversion helpers, `albatross` will retain these canonical fields
and return values in the canonical units unless the caller explicitly requests
conversion.

Python object constructors require `datetime` and `timedelta` values. ISO-8601
strings are parsed by the YAML/JSON loaders, not by the object constructors.

## Python Object API

The shortest Python workflow should be:

```python
from datetime import datetime, timedelta, timezone

import albatross as ms

scenario = ms.Scenario(
    name="ctd-example",
    deployment=datetime(2026, 4, 1, tzinfo=timezone.utc),
    scheduled_recovery=datetime(2026, 5, 31, tzinfo=timezone.utc),
    time_step=timedelta(hours=1),
    platform=ms.FixedMooring(
        temperature=ms.ConstantTemperature(8.0),
    ),
    battery=ms.Battery(
        capacity_ah=40.0,
        nominal_voltage_v=12.0,
        temperature_derating={8.0: 0.90},
    ),
    storage=ms.Storage(capacity_mb=1000.0),
    payloads=[
        ms.Payload(
            name="ctd",
            states={
                "idle": ms.PayloadState(
                    current_a=0.020,
                    data_mb_per_sample=0.0,
                ),
                "active": ms.PayloadState(
                    current_a=0.250,
                    data_mb_per_sample=5.0,
                ),
            },
            schedule=ms.IntervalSchedule(
                interval=timedelta(hours=1),
                active_duration=timedelta(minutes=2),
            ),
        )
    ],
)

result = ms.simulate(scenario)
summary = result.summary()
timeline = result.to_pandas()
```

### `Scenario`

```python
class Scenario:
    name: str
    deployment: datetime
    scheduled_recovery: datetime
    recovery_delay_days: float = 0.0
    time_step: timedelta
    platform: Platform
    battery: Battery
    storage: Storage
    payloads: list[Payload]
```

`scheduled_recovery` is the nominal recovery time.
The effective simulation horizon is the later of:

```text
scheduled_recovery
scheduled_recovery + recovery_delay_days
battery_exhaustion
storage_exhaustion
```

The engine may stop at the first battery or storage exhaustion event. If no
exhaustion occurs, it must continue through the scheduled recovery plus delay.

For the MVP, `recovery_delay_days` is a fixed delay and does not change the
mission end timestamp in place of a separate recovery timestamp.
The scheduled recovery and fixed delay are both preserved in the result.

### `FixedMooring`

```python
class FixedMooring:
    temperature: TemperatureSource
```

V0.1 supports only `FixedMooring`. Motion and hydrodynamics are out of scope.

### `ConstantTemperature`

```python
class ConstantTemperature:
    temperature_c: float
```

### `TemperatureSeries`

```python
class TemperatureSeries:
    timestamps: list[datetime]
    temperature_c: list[float]
```

Values between observations are linearly interpolated. Values before the first
observation or after the last observation use the nearest observation.
The result's `metadata` includes the interpolation and extrapolation rules.

### `Battery`

```python
class Battery:
    capacity_ah: float
    nominal_voltage_v: float
    temperature_derating: dict[float, float]
    self_discharge_per_day: float = 0.0
```

Temperature derating maps a Celsius value to a capacity multiplier.
At temperatures between exact keys, the engine linearly interpolates.
Below or above the configured range, it uses the nearest endpoint.
At each fixed step, the engine applies the multiplier for the temperature at
the step start. A decrease in temperature can reduce remaining usable capacity;
subsequent warming does not restore capacity. `usable_capacity_wh` reports the
derated capacity at deployment, and battery remaining percentages use that
initial value as their denominator. These rules are also exposed in
`SimulationResult.metadata` as `temperature_interpolation`,
`temperature_extrapolation`, and `temperature_derating_policy`.

`self_discharge_per_day` is interpreted as a fraction of usable capacity per day.
It is only included in v0.1 if validated with tests and explicitly documented.

### `Storage`

```python
class Storage:
    capacity_mb: float
    discard_overflow: bool = False
```

When `discard_overflow=False`, data production stops at capacity and the storage
exhaustion event is recorded. When `True`, data is accepted up to the remaining
capacity, excess data is counted as discarded, and storage exhaustion is not
reported. `SimulationResult.summary()` includes the cumulative discarded volume
as `storage_discarded_mb`.

### `PayloadState`

```python
class PayloadState:
    current_a: float
    data_mb_per_s: float = 0.0
    data_mb_per_sample: float = 0.0
```

A payload state must define at least one of `data_mb_per_s` or
`data_mb_per_sample`, although both may be zero for idle or sleep states.
The engine rejects simultaneous positive data rates and sample data unless the
configuration explicitly sets `combine_data=True`.

No data or current value may be negative.

### `IntervalSchedule`

```python
class IntervalSchedule:
    interval: timedelta
    startup_duration: timedelta = timedelta(0)
    active_duration: timedelta
    startup_state: str = "startup"
    active_state: str = "active"
    idle_state: str = "idle"
```

The schedule allocates each time step from:

```text
startup + active + remaining interval time
```

In v0.1, the exact fixed-step duration takes precedence over state transitions
that do not align with the configured time step. Both examples must therefore
partition complete 1-hour steps.

Startup duration, active duration, and interval must satisfy:

```text
startup_duration + active_duration <= interval
```

Schedule intervals and durations are stored as Python `timedelta` values after
YAML/ISO-8601 parsing.

### `Payload`

```python
class Payload:
    name: str
    states: dict[str, PayloadState]
    schedule: IntervalSchedule
```

Each payload schedule must use state names defined in `states`.

## YAML/JSON Configuration

YAML and JSON use the same field names and units as Python objects.
The JSON and YAML loaders must accept durations in ISO-8601 strings:

```yaml
time_step: "1h"
deployment: "2026-01-01T00:00:00Z"
scheduled_recovery: "2026-01-31T00:00:00Z"
recovery_delay_days: 3
```

V0.1 supports the duration forms `Nms`, `Ns`, `Nm`, `Nh`, and `Nd`.
Timestamps must include timezone information. Naive timestamps are rejected.

The loader returns a `Scenario` rather than an intermediate dictionary:

```python
scenario = ms.load_scenario("scenario.yaml")
scenario = ms.load_scenario("scenario.json")
```

Example configuration should use:

```yaml
name: ctd-example
time_step: "1h"
deployment: "2026-04-01T00:00:00Z"
scheduled_recovery: "2026-05-31T00:00:00Z"
recovery_delay_days: 0

platform:
  type: fixed_mooring
  temperature:
    type: constant
    temperature_c: 8

battery:
  capacity_ah: 40
  nominal_voltage_v: 12
  temperature_derating:
    "8": 0.90
  self_discharge_per_day: 0

storage:
  capacity_mb: 1000
  discard_overflow: false

payloads:
  - name: ctd
    states:
      idle:
        current_a: 0.020
        data_mb_per_sample: 0
      active:
        current_a: 0.250
        data_mb_per_sample: 5
    schedule:
      interval: "1h"
      startup_duration: "0m"
      active_duration: "2m"
```

Unknown fields are rejected rather than ignored.
YAML duplicate keys are rejected.

## Simulation Entry Points

```python
def simulate(scenario: Scenario) -> SimulationResult:
    ...

def load_scenario(path: str | pathlib.Path) -> Scenario:
    ...

def load_scenarios(path: str | pathlib.Path) -> list[Scenario]:
    ...
```

`simulate` returns a complete result even if a limit is reached.
It never raises for expected mission exhaustion.

## `SimulationResult`

The stable summary interface is:

```python
class SimulationResult:
    def summary(self) -> dict:
        ...

    def to_pandas(self) -> pandas.DataFrame:
        ...

    def to_xarray(self) -> xarray.Dataset:
        ...
```

`summary()` must contain:

```python
{
    "scenario_name": str,
    "deployment": datetime,
    "scheduled_recovery": datetime,
    "effective_recovery": datetime,
    "first_limiting_resource": "battery" | "storage" | None,
    "battery_exhaustion": datetime | None,
    "storage_exhaustion": datetime | None,
    "usable_capacity_wh": float,
    "battery_remaining_wh": float,
    "battery_remaining_percent": float,
    "storage_remaining_mb": float,
    "storage_used_mb": float,
    "storage_remaining_percent": float,
    "storage_discarded_mb": float,
    "recovery_margin_days": float,
    "survives_recovery": bool,
}
```

`recovery_margin_days` is:

```text
(battery_or_storage_exhaustion - effective_recovery) / 1 day
```

For a mission with no exhaustion, it is the time between effective recovery
and the final simulated timestamp. `survives_recovery` is `True` only when both
battery and storage are above zero at effective recovery.

## Timeline

`to_pandas()` returns one row for every fixed time step:

| Column | Unit |
| --- | --- |
| `timestamp` | timezone-aware datetime |
| `battery_remaining_wh` | Wh |
| `battery_remaining_percent` | percent |
| `storage_remaining_mb` | MB |
| `storage_used_mb` | MB |
| `storage_remaining_percent` | percent |
| `power_w` | W |
| `temperature_c` | C |
| `payload_state` | string or payload-state JSON-like value |
| `data_produced_mb` | MB |
| `battery_exhaustion` | boolean |
| `storage_exhaustion` | boolean |
| `recovery_marker` | boolean |

The row at a limit represents the step in which the limit occurred.
The timestamp index should be the `timestamp` column for pandas and a
`timestamp` coordinate for xarray.

`to_xarray()` contains the same values in a `timestamp`-dimensioned dataset.
The library is not required to create a multi-payload dimension in v0.1,
but the result should preserve payload state and data totals independently.

## Scenario Sweeps

V0.1 should expose:

```python
def sweep(
    base: Scenario,
    **parameter_sets: list,
) -> list[SimulationResult]:
    ...
```

Each keyword except `payloads` defines one sweep dimension. The engine runs the
Cartesian product in deterministic parameter-name order and preserves the
provided order of values within each dimension. Every generated scenario is
validated before simulation. Sweep dimensions must be non-empty lists.

Nested field paths use `__` between field names. Lists can be indexed
numerically. For example:

```python
from datetime import timedelta

results = ms.sweep(
    base_scenario,
    battery__capacity_ah=[40.0, 50.0, 60.0],
    payloads__0__schedule__active_duration=[
        timedelta(minutes=2),
        timedelta(minutes=5),
    ],
)
```

`payloads=[...]` replaces the complete payload list for every generated
scenario; it is not itself a sweep dimension. Each result's `scenario_name`
and `metadata["sweep_parameters"]` record the selected assumptions.
Unknown paths, overlapping paths, non-list values, and empty dimensions raise
`ScenarioValidationError`.

The implementation may return a result list and a helper for pandas/xarray
conversion instead of requiring a custom sweep container.

`summarize_sweep(base, results)` returns a dictionary with `minimum`,
`nominal`, and `maximum` summary dictionaries. The nominal is a new simulation
of `base`; the minimum and maximum are selected from `results` by lowest and
highest `recovery_margin_days`. Ties are resolved by scenario name in
ascending order. An empty or invalid result list raises
`ScenarioValidationError`.

```python
results = ms.sweep(
    base_scenario,
    battery__capacity_ah=[40.0, 50.0, 60.0],
)
summary = ms.summarize_sweep(base_scenario, results)
minimum = summary["minimum"]
nominal = summary["nominal"]
maximum = summary["maximum"]
```

## Optional Plotting

Install matplotlib support with:

```bash
python -m pip install "albatross-marine[plotting]"
```

The plotting functions import matplotlib only when called. Importing
`albatross` and using the simulation API do not require the plotting extra.
Each function accepts an optional matplotlib axes object and returns the axes:

```python
battery_axes = ms.plot_battery(result)
storage_axes = ms.plot_storage(result)
margin_axes = ms.plot_recovery_margin(result)
```

Battery and storage plots show remaining Wh and MB over time, respectively,
with a vertical exhaustion marker when applicable. The recovery-margin plot
shows the scenario's margin in days relative to a zero-day reference.

## Validation and Exceptions

`ScenarioValidationError` should include:

- configuration field name;
- stable machine-readable code;
- human-readable explanation;
- the closest valid alternative when practical.

Examples:

```text
battery.capacity_ah must be greater than zero
payloads[0].schedule.interval must be at least one time step
payloads[0].states.active.current_a must not be negative
deployment must be timezone-aware
storage.capacity_mb must be greater than zero
```

Validation happens at object construction and again at `load_scenario`.
The engine must validate before the mission timeline is created.

The following situations are exceptions:

- malformed configuration;
- unknown fields;
- invalid duration or timestamp;
- missing required state or schedule fields;
- overlapping or incompatible payload schedules;
- a time step that cannot divide the mission timeline;
- temperatures outside finite ranges.

Battery and storage exhaustion are data in the result, not exceptions.

## Compatibility Rule

The public API must make it difficult to accidentally mix units.
Consequently:

- public capacity fields use Ah;
- public energy fields use Wh;
- public power fields use W;
- public storage fields use MB;
- public temperature fields use C;
- public data fields use MB or MB/s;
- public schedule fields use timedelta or approved duration strings.
