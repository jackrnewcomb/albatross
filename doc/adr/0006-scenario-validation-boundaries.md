# ADR 0006: Scenario Validation and Exhaustion Behavior

- Status: Accepted
- Date: 2026-12-13

## Context

The MVP must distinguish invalid configuration from expected mission failure.
Malformed input should stop before simulation. Battery or storage exhaustion
is a normal scenario result that must be represented in the timeline and
summary.

## Decision

The library will validate scenarios before creating the mission timeline.

Validation covers:

- required fields;
- unknown fields;
- numeric ranges;
- timestamps and durations;
- schedule and state compatibility;
- temperature values;
- battery and storage capacity;
- payload current and data values.

The `Scenario` constructor and configuration loaders will both validate.

Expected exhaustion is not an exception:

- battery exhaustion produces `battery_exhaustion`;
- storage exhaustion produces `storage_exhaustion`;
- the first limiting resource is included in the summary;
- simultaneous exhaustion is reported as battery exhaustion for v0.1.

## Alternatives Considered

### Let the engine stop at exceptions

Advantages:

- small implementation.

Disadvantages:

- exhaustion becomes an error despite being a normal planning outcome;
- callers cannot receive partial timeline or margin data;
- notebooks and sweeps become error-heavy.

### Defer all validation to the engine

Advantages:

- fewer constructor methods.

Disadvantages:

- invalid input can create confusing partial state;
- Python and file-based users receive inconsistent errors;
- engine can be called with dictionaries instead of validated objects.

### Silent coercion

Advantages:

- convenient for imperfect configuration.

Disadvantages:

- silently changes unit or schedule meaning;
- masks typos and duplicate values;
- unsuitable for scientific reproducibility.

## Consequences

Positive:

- planning exhaustion is consistently returned as data;
- invalid files fail before simulation;
- Python and YAML/JSON workflows share validation;
- machine-readable codes support automation and tests.

Costs:

- constructor APIs require validation code;
- YAML and JSON loaders require schema-like rules;
- strict unknown-field handling may inconvenience future integrations;
- no silent unit conversion is available.

This is the validation boundary required by [public-api.md](../public-api.md)
and [validation-plan.md](../validation-plan.md).
