# MVP: Mission Endurance & Margin Calculator

## Purpose

Build the smallest useful version of `marinesim`: a transparent Python library that answers one primary question:

> For a moored instrument deployment, how long can it operate before power or storage becomes the limiting resource?

The MVP replaces the common spreadsheet workflow for estimating battery life and memory consumption. It is not a complete ocean-simulation platform.

## Target User

The first release is for marine field technicians, engineers, and researchers who can run Python or edit a YAML/JSON scenario and need to:

- compare duty cycles;
- size batteries and storage;
- test temperature effects;
- estimate conservative recovery margins;
- produce reproducible tables and plots.

## MVP Workflows

The library must support these workflows:

1. **Estimate endurance**
   - A user defines one moored platform, one or more payloads, a battery, storage, a mission timeline, and duty-cycle schedules.
   - The library calculates when power or storage is exhausted.

2. **Compare duty cycles**
   - A user varies sampling frequency, active duration, cycle interval, transmit interval, or data type.
   - The library produces a table or plot of endurance and storage use.

3. **Test environmental assumptions**
   - A user supplies time-series temperature data.
   - The library applies a documented battery temperature derating model.

4. **Apply recovery margin**
   - A user adds a fixed recovery delay.
   - The library reports usable margin and identifies whether the configured battery or storage is expected to survive pickup.

5. **Sweep scenario assumptions**
   - A user varies battery capacity, duty cycle, temperature, or recovery delay.
   - The library returns reproducible scenario summaries and failure diagnostics.

## MVP Scope

### Platform

Support one fixed or moored platform for v0.1:

- deployment and recovery timestamps;
- ambient temperature time series;
- optional fixed recovery delay;
- zero or more payloads.

Do not model platform motion, hydrodynamics, mooring mechanics, gliders, buoys with drift, or underwater navigation.

### Battery

Support a capacity-based battery model:

- usable nominal capacity;
- nominal voltage;
- voltage-independent effective capacity for the MVP;
- temperature derating as an explicit capacity multiplier or lookup curve;
- self-discharge rate;
- total consumption by simulated time step.

The MVP may use a simple coulomb-counting model. It must not present this model as a live battery-state-of-charge model or as a substitute for manufacturer discharge testing.

### Storage

Support a capacity-based storage model:

- available capacity;
- data production rate per payload;
- optional data discard or overwrite policy;
- write overhead;
- storage fill and exhaustion events.

The MVP should be able to aggregate sensor data, but it should not model filesystems, compression, corruption, or telemetry acknowledgments.

### Payloads

Represent payloads using a common, simple state model:

- idle state;
- active state;
- sleep state;
- startup or warm-up state;
- fixed current for each state;
- fixed data-production rate for each state;
- duty-cycle or recurring event schedule.

Initial examples should include:

- passive acoustic recorder;
- CTD or environmental sensor;
- acoustic telemetry receiver;
- a generic custom payload.

Instrument-specific profiles should be provided as data and treated as approximate defaults unless backed by a cited test or published specification.

### Environment

For v0.1:

- accept scalar or time-series temperature;
- interpolate irregular temperature observations over the mission timeline;
- accept a fixed ambient temperature profile in YAML/JSON;
- optionally load a local CSV time series.

Sea state, ambient noise, and weather-window simulations are not required for v0.1.

### Logistics

Support:

- scheduled recovery date;
- fixed delay in days;
- the scenario end date implied by recovery delay;
- survival and first-limit diagnostics.

Do not model vessel availability, transit, cost, route planning, or probabilistic weather windows in v0.1.

### API

The library should provide:

- Python objects for users who need full control;
- YAML/JSON scenarios for repeatable configurations;
- validation with actionable messages;
- standard pandas/xarray-compatible time-series and summary results;
- optional matplotlib plot helpers.

A small scenario should be readable in roughly 20 lines of Python or one clear configuration file.

## Proposed Architecture

```text
marinesim/
├── core/
│   ├── engine.py       # Fixed-step state transitions and event loop
│   ├── clock.py        # Mission timeline and recurring schedules
│   └── results.py      # Time-series output and failure summaries
├── models/
│   ├── power.py        # Coulomb counting and temperature derating
│   ├── storage.py      # Storage production and capacity limits
│   ├── payload.py      # Payload state and duty-cycle models
│   └── scenario.py     # Scenario composition and validation
├── environment/
│   └── forcing.py      # Scalar and time-series temperature interpolation
├── io/
│   └── config.py       # YAML/JSON loading and validation
└── plotting/
    └── reports.py      # Optional battery, storage, and margin plots
```

The core engine should use fixed time steps and preserve every state transition as inspectable output. The first implementation should prioritize correctness and transparent assumptions over numerical or Monte Carlo features.

## Output Contract

Every simulation should return:

- timestamp;
- battery capacity remaining;
- estimated battery-state percentage;
- storage capacity remaining;
- storage percentage used;
- active power consumption;
- data produced;
- payload state;
- environmental temperature;
- recovery margin;
- first limiting resource;
- exhaustion or recovery event timestamps.

The same core result should be usable by both a notebook and a plotting/reporting layer.

## Scenario Sweeps

The MVP should support parameter sweeps with:

- cartesian or explicit scenario lists;
- fixed seeds only where stochastic behavior is deliberately introduced;
- scenario names and input assumptions in output;
- export to pandas and xarray;
- summaries for minimum, nominal, and maximum configured assumptions.

Probabilistic weather, sensor-event detection, and uncertain battery distributions are planned enhancements rather than v0.1 requirements.

## Validation and Acceptance

The MVP is complete when it can:

1. load and validate a YAML/JSON scenario;
2. simulate a fixed mooring over a configurable duration;
3. apply temperature derating from an explicit curve;
4. simulate battery and storage exhaustion;
5. apply a fixed recovery delay;
6. compare at least two duty-cycle scenarios;
7. report and export the first limiting resource;
8. produce a battery/storage timeline and recovery-margin summary;
9. pass tested examples for energy-only, storage-only, temperature, and recovery-delay cases;
10. reproduce the same output for the same input.

The documentation should include worked examples for:

- a passive acoustic recorder;
- a CTD or environmental sensor;
- battery-only versus storage-only exhaustion;
- a recovery delay that crosses a mission margin.

## Explicit Non-Goals

The following are outside the MVP:

- gliders and drifting platforms;
- hydrodynamics or mooring mechanics;
- event-level acoustic detection;
- biofouling or sensor degradation models;
- probabilistic weather and sea-state generation;
- vessel routing and transit-time optimization;
- real-time telemetry;
- ship scheduling or operations planning;
- financial costing;
- black-box machine-learning predictions;
- filesystem and file-format fidelity;
- a graphical user interface.

## Evolution Path

After the MVP is validated:

- add public NOAA, Argo, and other environmental data adapters;
- add stochastic historical weather scenarios and recovery delays;
- add storage, compression, transmission, and buffer behaviors;
- add gliders and drifting platforms;
- add multi-instrument and shared-bus power models;
- add route and vessel-logistics constraints;
- add data-yield and biological-event models;
- add specialist instrument profiles and community validation.

These extensions belong in later releases only when users demonstrate a need for them.
