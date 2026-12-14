# MVP Validation and Test Plan

This document defines how to verify that `albatross` v0.1 is numerically
correct, reproducible, and safe to use for planning estimates.

## Validation Goals

The MVP must demonstrate:

1. correct fixed-step energy accounting;
2. correct storage accounting;
3. correct temperature derating;
4. correct duty-cycle state transitions;
5. correct battery and storage exhaustion timestamps;
6. correct recovery-delay and recovery-margin calculations;
7. equivalent Python and YAML/JSON behavior;
8. deterministic output for identical inputs;
9. actionable configuration errors;
10. clear separation between model estimates and instrument guarantees;
11. correct minimum/nominal/maximum sweep summaries;
12. useful optional plots of battery, storage, and recovery margin.

Validation is not a claim that the library predicts real battery or sensor
behavior exactly. It demonstrates that the implementation follows the declared
model and configuration.

## Test Layers

### 1. Unit Tests

Unit tests cover isolated functions and dataclasses.

#### Battery tests

- nominal 100 Ah, 12 V battery has 1200 Wh nominal capacity;
- 80% derating produces 960 Wh usable capacity;
- capacity at an exact temperature key returns the exact multiplier;
- capacity between temperature keys is linearly interpolated;
- capacity below the curve range uses the lowest endpoint;
- capacity above the curve range uses the highest endpoint;
- consumption of 12 Wh uses 1 Ah for a 12 V battery;
- zero self-discharge does not alter capacity over time;
- remaining capacity never becomes negative;
- exhausted capacity reports the first crossing time step.

#### Storage tests

- storage starts with zero used capacity;
- 5 MB per sample produces the configured daily and mission totals;
- 384 KB/s for 600 seconds produces 230.4 MB;
- storage fill is capped at capacity;
- storage at zero is not treated as a successful mission;
- storage exhaustion stops once the limit is reached;
- no data is counted twice at a state boundary;
- overflow behavior is disabled unless explicitly enabled.

#### Payload and scheduling tests

- a 1-hour interval with 2-minute active and no startup uses 58 idle minutes;
- a 1-hour interval with 2-minute startup and 10-minute active uses 48 sleep minutes;
- startup, active, and idle states appear only in the configured durations;
- no state consumes data when it has a zero data rate;
- sample data is emitted once per active cycle;
- a schedule crossing midnight remains assigned to the original cycle;
- schedules outside one interval are rejected;
- interval and state durations must be non-negative;
- startup plus active duration cannot exceed interval duration;
- payload state names must exist.

#### Environment tests

- constant temperature remains unchanged;
- exact temperature observations are returned exactly;
- values between observations use linear interpolation;
- values before the first observation use the first value;
- values after the last observation use the last value;
- temperature derating is applied at each step's starting temperature;
- cooling may reduce remaining capacity, and later warming does not restore it;
- timezone-aware mission timestamps use the same points;
- non-finite temperatures are rejected;
- missing and duplicate timestamps are rejected.

#### Recovery tests

- a zero-day delay leaves scheduled recovery unchanged;
- a 3-day delay moves effective recovery by exactly 72 hours;
- a resource that exhausts after recovery has a positive recovery margin;
- a resource that exhausts before recovery has a negative recovery margin;
- battery and storage survival are evaluated independently;
- a mission survives only if both battery and storage remain above zero;
- an exhaustion timestamp does not imply that the recovery timestamp is altered.

### 2. Analytical Integration Tests

These tests use hand-calculated results and must pass before releasing any
example data.

#### Passive acoustic recorder

The scenario is defined in [scenarios.md](scenarios.md).

Assertions:

```text
usable capacity = 960 Wh
battery endurance = 960 / 27.90912 = approximately 34.40 days
data per cycle = 230.4 MB
data per day = 5529.6 MB
storage exhaustion = 8000 / 5529.6 = approximately 1.45 days
first limiting resource = storage
battery remains positive at storage exhaustion
```

The implementation should not round to whole days before exhaustion comparison.

Test expectations should use an absolute tolerance of 0.01 day for total
endurance and storage exhaustion unless the fixed time step changes the
reported timestamp.

The one-hour fixed time step can only report exhaustion at an hour boundary.
The close-form result is a check value, while the timeline timestamp is the
first integer-hour point at or beyond the modeled limit.

#### CTD

The scenario is defined in [scenarios.md](scenarios.md).

Assertions:

```text
usable capacity = 432 Wh
battery endurance = 432 / 7.968 = approximately 54.22 days
data per cycle = 5 MB
data per day = 120 MB
storage exhaustion = 1000 / 120 = approximately 8.33 days
first limiting resource = storage
battery remains positive at storage exhaustion
```

The implementation should preserve a 5 MB sample at 2-minute active duration
and emit exactly 24 samples per day.

#### Energy-only case

Create a scenario with enough storage that battery exhaustion occurs first.

Assertions:

```text
first limiting resource = battery
storage exhaustion = None
storage remains above zero at battery exhaustion
```

#### Storage-only case

Create a scenario with enough battery that storage exhaustion occurs first.

Assertions:

```text
first limiting resource = storage
battery exhaustion = None
battery remains above zero at storage exhaustion
```

#### Simultaneous exhaustion

When a scenario reaches battery and storage at the same timestamp:

```text
first limiting resource = "battery"
```

Battery is the tie-breaking result for v0.1 and must be included in the result
metadata. This rule should be revisited when multiple battery rails or
platform-wide limits are modeled.

#### Recovery delay

Use an exhaustion point 25 days after deployment and an effective recovery
31 days after deployment:

```text
recovery_margin_days = -6
survives_recovery = false
```

Use an exhaustion point 35 days after deployment and an effective recovery
31 days after deployment:

```text
recovery_margin_days = 4
survives_recovery = true
```

The final recovery margin and survival fields must be calculated separately:

- exhaustion after recovery: exhaustion may occur after the recovery timestamp;
- positive margin does not mean the mission has been declared successful;
- survival requires positive battery and storage at effective recovery.

### 3. Reproducibility Tests

- run the same scenario object twice and compare all output columns exactly;
- run the same YAML scenario twice and compare all output values exactly;
- run Python and YAML representations of the same scenario and compare values;
- run different scenario orders and verify that named summary fields match;
- run scenario sweeps and verify that the output order is deterministic;
- avoid floating-point-only-equality assertions for result values;
- use stable tolerances for continuous energy and data values;
- compare `datetime` values and boolean flags exactly.

### 4. Configuration Tests

The loader must reject:

- unknown top-level or nested fields;
- duplicate YAML keys;
- invalid JSON or YAML syntax;
- naive timestamps;
- deployment after scheduled recovery;
- zero or negative battery capacity;
- zero or negative voltage;
- zero or negative storage capacity;
- negative current;
- negative data production;
- invalid temperature values;
- schedule active or startup duration longer than interval;
- interval shorter than one time step;
- payload state names missing from states;
- schedule state names missing from payload states;
- negative or non-finite numerical values;
- lists where scalar values are required.

Validation should include the complete field path and one stable code:

```text
SCENARIO_DEPLOYMENT_AFTER_RECOVERY
BATTERY_CAPACITY_NOT_POSITIVE
STORAGE_CAPACITY_NOT_POSITIVE
PAYLOAD_CURRENT_NOT_POSITIVE
PAYLOAD_STATE_MISSING
SCHEDULE_DURATION_INVALID
TEMPERATURE_NOT_FINITE
CONFIG_UNKNOWN_FIELD
CONFIG_DUPLICATE_KEY
```

The test suite should assert both the code and field path.

### 5. DataFrame and Dataset Tests

For `to_pandas()`:

- `timestamp` is timezone-aware;
- the index equals the `timestamp` column;
- timestamp count equals fixed time steps;
- battery and storage never become negative;
- `battery_remaining_percent` is from 0 to 100;
- `storage_remaining_percent` is from 0 to 100;
- the first exhaustion row has the matching exhaustion flag;
- recovery marker is set at or on the first step at or after effective recovery;
- column names and units match `public-api.md`;
- index and values are deterministic.

For `to_xarray()`:

- `timestamp` is a coordinate;
- numeric timeline values match the pandas representation;
- no unrequested dimensions are introduced;
- values match `to_pandas()` for the corresponding timestamps;
- each value field retains units in metadata or attributes.

### 6. Documentation and Example Tests

The documentation examples must be executable and tested.

- the YAML scenarios in `scenarios.md` should load and match documented expected values;
- Python and YAML representations of the CTD example should produce equivalent results;
- every public Python code sample should compile.

### 7. Sweep and Plot Tests

- Cartesian sweep order and scenario names are deterministic;
- minimum and maximum summaries are selected by recovery margin;
- the nominal summary is a fresh simulation of the unswept base scenario;
- equal recovery margins use scenario name as a deterministic tie-breaker;
- plotting helpers return the supplied axes and show the result timeline or margin;
- importing `albatross` does not require matplotlib; calling a plot helper without the plotting extra gives an actionable installation error.

## Numerical Tolerances

Use these defaults unless a test has a stronger reason:

| Quantity | Relative tolerance | Absolute tolerance |
| --- | --- | --- |
| Watt-hours | 1e-9 | 1e-9 Wh |
| Amp-hours | 1e-9 | 1e-9 Ah |
| Megabytes | 1e-9 | 1e-9 MB |
| Percent | 1e-9 | 1e-9 percent |
| Days | 1e-9 | 0.01 day |
| Timestamp | exact | none |

Floating-point values should be rounded only for display, not stored values.
The engine should use a fixed multiplication and subtraction order:

```text
energy = voltage * current * elapsed_hours
remaining = remaining - energy
```

The data update order should use:

```text
storage_used = storage_used + data_produced
storage_remaining = storage_capacity - storage_used
```

## Benchmark and Real-Data Strategy

Analytical and synthetic cases are the v0.1 validation basis. They verify that
the implementation follows its declared equations and configuration; they do
not establish real-world predictive accuracy. A real or public benchmark is a
follow-up validation goal and is not a v0.1 release gate.

When a suitable public or field data source becomes available, each benchmark
record should identify:

- source;
- license;
- instrument model;
- battery chemistry;
- nominal battery specification;
- actual or approximate temperature;
- duty cycle;
- measured depletion or storage result;
- known gaps and uncertainty.

Benchmarks should not be accepted merely because they look plausible. Use
measurements to evaluate model behavior, not tune the model to one device
unless the instrument profile is explicitly published. If source data is
incomplete, document the missing fields and avoid silently filling them with
assumptions.

## Versioned Validation Files

The worked scenarios in `scenarios.md` are executable configuration examples
and are loaded by tests. They currently serve as analytical examples rather
than measured field benchmarks. When external benchmark data is added, fixture
files should be:

- reproducible;
- small;
- public or synthetic;
- license-clear;
- versioned with the test suite.

The repository may then maintain:

```text
tests/fixtures/scenarios/passive_acoustic.yaml
tests/fixtures/scenarios/ctd.yaml
tests/fixtures/expected/passive_acoustic.csv
tests/fixtures/expected/ctd.csv
tests/fixtures/temperature.csv
```

## CI Requirements

The test suite must run on every pull request:

- unit tests;
- analytical integration tests;
- configuration tests;
- reproducibility tests;
- documentation examples;
- packaging/import checks;
- sweep aggregation and plotting tests;
- Python lint and type checks.

A change should not merge if it alters expected example totals without updating
the scenario, formulas, and review explanation in the same change.

## Acceptance Criteria

The MVP is considered validated when:

1. all unit test groups pass;
2. both worked examples match documented totals;
3. energy-only and storage-only tests pass;
4. simultaneous exhaustion follows the documented tie-break;
5. Python and YAML/JSON scenarios produce equivalent results;
6. fixed time steps produce an exhaustion timestamp;
7. negative or malformed inputs are rejected before simulation;
8. the same scenario is reproducible across repeated runs;
9. DataFrame and Dataset outputs match the documented contract;
10. analytical validation and documented examples pass; empirical validation against real or public data is explicitly deferred and not required for the v0.1 release.
