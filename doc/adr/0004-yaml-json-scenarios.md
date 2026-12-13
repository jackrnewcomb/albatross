# ADR 0004: YAML and JSON Scenario Files

- Status: Accepted
- Date: 2026-12-13

## Context

Users need reproducible and shareable scenario definitions. Python objects
provide control and validation, but configuration files are more convenient
for technicians, version control, and archived field plans.

YAML offers readable human-authored configuration, while JSON provides strict
syntax and interoperable machine-generated input.

## Decision

The MVP will support both YAML and JSON.

Both formats will:

- map to the same `Scenario` object model;
- reject unknown fields;
- reject duplicate YAML keys;
- require timezone-aware timestamps;
- use explicit canonical duration and unit field names;
- produce `ScenarioValidationError` for invalid input.

YAML is the recommended authoring format for hand-written examples.
JSON remains available for machine-generated or strict interchange use.

The loader will return a `Scenario`; it will not return an unvalidated
configuration dictionary.

## Alternatives Considered

### Python-only configuration

Advantages:

- no parser or schema maintenance;
- arbitrary model composition;
- direct IDE support.

Disadvantages:

- difficult to exchange between tools;
- harder to archive for proposals and field operations;
- no simple hand-authored configuration for non-programmers.

### JSON-only configuration

Advantages:

- strict syntax;
- broad tooling support;
- simple schemas.

Disadvantages:

- verbose and less convenient for long scenarios;
- weaker experience for hand-written field configurations.

### TOML or INI

Advantages:

- readable;
- standard parser support.

Disadvantages:

- less suitable for nested payload state models;
- weaker ecosystem recognition for the target scientific workflows.

## Consequences

Positive:

- field plans are reviewable and reproducible;
- both human and machine workflows are supported;
- the public Python API remains independent of file format.

Costs:

- YAML parser dependencies and safe-loading rules require maintenance;
- duplicate key detection requires custom YAML handling;
- JSON and YAML loaders need cross-format tests;
- configuration conversion may not preserve comments.

The configuration contract in [public-api.md](../public-api.md) is
authoritative.
