# ADR 0001: Fixed-Step Simulation Engine

- Status: Accepted
- Date: 2026-12-13

## Context

The MVP must calculate battery and storage outcomes for fixed moored
deployments. It must be understandable to field engineers and reproducible in
Python and documentation examples.

The engine could use either fixed time steps or discrete events. Event-driven
simulation could better represent arbitrary state changes, while fixed steps
provide simpler auditability and output.

## Decision

The MVP will use a fixed-step simulation engine.

The engine:

- advances one configured `time_step` at a time;
- calculates payload states for each complete step;
- updates battery and storage once per step;
- records every step in the timeline;
- stops at battery or storage exhaustion;
- continues through effective recovery for no-exhaustion scenarios.

The configured step must be one or more seconds and must partition the mission
timeline cleanly. A fixed step of one hour is the documented default unit for
examples, not a library-wide requirement.

The event loop is responsible for applying power, data, temperature, and
recovery state changes. It must not interpolate or hide transitions inside
black-box numerical methods.

## Alternatives Considered

### Discrete-event engine

Advantages:

- efficient for sparse events;
- naturally represents state changes;
- can calculate exact crossing intervals.

Disadvantages:

- more complex output alignment;
- harder to compare scenarios at different event schedules;
- state crossings and fixed recovery markers require additional interpolation;
- less intuitive for spreadsheet and field-tech users.

### Variable-step engine

Advantages:

- fewer steps for slowly changing scenarios;
- can concentrate resolution near state changes.

Disadvantages:

- unstable step boundaries across scenario sweeps;
- difficult to reproduce exact timeline output;
- more opportunities for hidden numerical differences.

## Consequences

Positive:

- timelines are easy to inspect;
- scenario comparisons use common timestamps;
- implementation and tests remain small;
- DataFrame and xarray output have a natural row or coordinate per step.

Costs:

- timelines may contain large step counts for long deployments;
- an exhaustion crossing is reported at the first completed step, not inside
  that step;
- sub-step startup or sample boundaries require a fixed-step scheduling rule;
- event accuracy depends on the chosen time step.

The continuous closed-form endurance value may be included for reference, but
the first exhaustion timestamp is a fixed-step result.

## Status at Future Releases

Later releases may add adaptive or event-driven engines if they preserve the
fixed-step engine and output contract. They must not silently replace v0.1
numerical behavior.
