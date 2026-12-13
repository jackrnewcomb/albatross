# ADR 0005: Data Production and Payload State Model

- Status: Accepted
- Date: 2026-12-13

## Context

The MVP must combine a payload duty cycle with power and storage models.
Examples need both continuous data production and sample-based data
production.

For example:

- a recorder may produce data continuously while active;
- a CTD may produce one fixed-size sample after each active interval.

The model must represent these behaviors without pretending to understand
file formats or compression.

## Decision

A payload state will support two optional data fields:

- `data_mb_per_s`;
- `data_mb_per_sample`.

Continuous data is integrated over the fraction of an active step in which the
state is active:

```text
data_mb = data_mb_per_s * elapsed_seconds / 1e6 bytes conversion
```

Sample data is emitted once for each completed sample or active schedule cycle.
The payload model will not infer samples inside a state by default.

Initial schedule data uses:

```text
IntervalSchedule(
    interval,
    startup_duration,
    active_duration,
)
```

The engine partitions each interval into startup, active, and idle/sleep time.
The remaining interval duration is assigned to the payload's idle state.

## Alternatives Considered

### Continuous data rate only

Advantages:

- simple;
- directly represents recorder streaming.

Disadvantages:

- awkward for fixed-size CTD samples;
- does not represent per-sample sensor output.

### Sample data only

Advantages:

- natural for many environmental sensors;
- simple storage planning.

Disadvantages:

- unsuitable for continuous acoustic or image streams;
- repeated partial samples are difficult to represent.

### File-based data model

Advantages:

- could include headers and compression;
- can represent real file sizes.

Disadvantages:

- requires format-specific logic;
- misleading if sensor or filesystem behavior is unknown;
- outside the MVP.

## Consequences

Positive:

- one state model supports the initial recorder and CTD examples;
- storage totals remain auditable;
- future write and buffer models can be added as separate behaviors.

Costs:

- payload state order must be fixed by the schedule;
- state transitions are coarse at fixed time steps;
- continuous and sample data in the same state require explicit validation;
- file format and compression fidelity remain out of scope.

The result must preserve which payload state was active and the data produced
per fixed time step.
