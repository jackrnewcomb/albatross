# MVP Example Scenarios

This document defines the first two worked examples and their expected results.
These examples are acceptance references for the MVP implementation. Their
configuration blocks use the canonical YAML schema from
[public-api.md](public-api.md).

## Shared Units and Rules

The MVP uses the following units unless a configuration explicitly states otherwise:

| Quantity | Unit |
| --- | --- |
| Battery capacity | amp-hours (Ah) |
| Battery voltage | volts (V) |
| Current | amperes (A) |
| Energy | watt-hours (Wh) |
| Data and storage | decimal megabytes (MB) and gigabytes (GB) |
| Time | hours, days, or ISO-8601 timestamps |
| Temperature | degrees Celsius (C) |

The v0.1 fixed-step calculation uses:

```text
energy_wh = voltage * average_current_a * elapsed_hours
capacity_remaining_wh = capacity_remaining_wh - energy_consumed_wh
storage_remaining_mb = storage_remaining_mb - data_produced_mb
usable_capacity_wh = nominal_capacity_ah * nominal_voltage_v * temperature_multiplier
```

Battery and storage exhaustion occur at or below zero remaining capacity.
The first limiting resource is battery only if it reaches zero before storage.
It is storage only if storage reaches zero before battery.

The MVP reports the first completed time step at or after a resource limit is
crossed. Continuous endurance and storage calculations below are analytical
checks; timeline exhaustion timestamps are rounded up to the configured
one-hour step.

---

## Example 1: Passive Acoustic Recorder

### Purpose

Compare a 30-day deployment against battery and storage limits for a recorder that
samples for 10 minutes every hour.

### Configuration

```yaml
name: passive-acoustic-30-day
time_step: "1h"
deployment: "2026-01-01T00:00:00Z"
scheduled_recovery: "2026-01-31T00:00:00Z"
recovery_delay_days: 3

platform:
  type: fixed_mooring
  temperature:
    type: constant
    temperature_c: 4

battery:
  capacity_ah: 100
  nominal_voltage_v: 12
  temperature_derating:
    "4": 0.80
  self_discharge_per_day: 0

storage:
  capacity_mb: 8000
  discard_overflow: false

payloads:
  - name: passive-acoustic-recorder
    states:
      sleep:
        current_a: 0.0128
        data_mb_per_s: 0
      startup:
        current_a: 0.100
        data_mb_per_s: 0
      active:
        current_a: 0.320
        data_mb_per_s: 0.384
    schedule:
      interval: "1h"
      startup_duration: "2m"
      active_duration: "10m"
      idle_state: sleep
```

The active data rate is calculated from a 192 kHz, 16-bit, mono recording:

```text
192000 samples/s * 2 bytes/sample = 384000 bytes/s
384000 bytes/s = 0.384 MB/s
10 minutes * 60 seconds/minute * 0.384 MB/s = 230.4 MB/cycle
```

### Expected Energy Calculation

```text
usable capacity = 100 Ah * 12 V * 0.80
                 = 960 Wh

one 60-minute cycle:
startup   = 12 V * 0.100 A * (2/60 h) = 0.40 Wh
active    = 12 V * 0.320 A * (10/60 h) = 0.64 Wh
sleep     = 12 V * 0.0128 A * (48/60 h) = 0.12288 Wh
cycle     = 1.16288 Wh

daily      = 24 * 1.16288 Wh = 27.90912 Wh/day
endurance  = 960 Wh / 27.90912 Wh/day = 34.397 days
```

The `temperature_derating` entry at 4 C supplies a capacity multiplier directly.
The exact usable capacity in this example is:

```text
usable capacity = 100 Ah * 12 V * 0.80
                 = 960 Wh
```

The remaining example values use that effective capacity.

### Expected Storage Calculation

```text
data/cycle = 230.4 MB
data/day   = 24 * 230.4 MB = 5529.6 MB/day
storage days = 8000 MB / 5529.6 MB/day = 1.4467 days
```

The passive-acoustic example therefore is storage-limited almost immediately when
the capacity is 8 GB. It is not a realistic 30-day endurance example with 192 kHz
continuous-write-equivalent duty, but it is useful for exposing storage bottlenecks.

### Expected Results

With a 30-day scheduled mission and 3-day recovery delay:

| Metric | Expected result |
| --- | --- |
| Usable battery capacity | 960 Wh |
| Battery endurance | about 34.40 days |
| Storage produced per day | 5529.6 MB |
| Storage exhaustion | about 1.45 days |
| Recovery-survival battery state | battery survives the 33-day horizon |
| Recovery-survival storage state | storage is exhausted before recovery |
| First limiting resource | storage |

The library should return storage exhaustion approximately 1.45 days after deployment.
It should not list battery exhaustion as the first limit.

---

## Example 2: CTD

### Purpose

Provide a storage-only or battery-only comparison using a low-duty-cycle
environmental sensor.

### Configuration

```yaml
name: ctd-recovery-delay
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

A 2-minute active sample produces 5 MB:

```text
5 MB / sample
24 samples/day
120 MB/day
storage exhaustion = 1000 MB / 120 MB/day = 8.333 days
```

### Expected Energy Calculation

```text
usable capacity = 40 Ah * 12 V * 0.90 = 432 Wh

one 60-minute cycle:
idle   = 12 V * 0.020 A * (58/60 h) = 0.232 Wh
active = 12 V * 0.250 A * (2/60 h) = 0.100 Wh
cycle  = 0.332 Wh

daily      = 24 * 0.332 Wh = 7.968 Wh/day
endurance  = 432 Wh / 7.968 Wh/day = 54.216 days
```

### Expected Storage Calculation

```text
data/sample = 5 MB
data/day = 24 * 5 MB = 120 MB/day
storage exhaustion = 1000 MB / 120 MB/day = 8.333 days
```

### Expected Results

| Metric | Expected result |
| --- | --- |
| Usable battery capacity | 432 Wh |
| Battery endurance | about 54.22 days |
| Data per day | 120 MB |
| Storage exhaustion | about 8.33 days |
| First limiting resource | storage |

## Acceptance Notes

The first implementation must pass at least these assertions:

1. Example 1 battery endurance is approximately 34.40 days.
2. Example 1 storage exhaustion is approximately 1.45 days.
3. Example 1 reports storage as the first limiting resource.
4. Example 2 battery endurance is approximately 54.22 days.
5. Example 2 storage exhaustion is approximately 8.33 days.
6. Example 2 reports storage as the first limiting resource.
7. The same scenario produces the same timestamps and totals.
8. A zero self-discharge battery and constant temperature produce no hidden decay.
9. A 1-hour fixed time step must include startup, active, and idle periods once per cycle.
10. Output units must remain Wh, Ah, MB, and GB as specified by the scenario or result contract.
