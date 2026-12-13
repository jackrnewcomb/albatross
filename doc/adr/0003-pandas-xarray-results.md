# ADR 0003: pandas and xarray Result Support

- Status: Accepted
- Date: 2026-12-13

## Context

The core engine needs a stable result representation that is:

- easy to inspect;
- compatible with notebooks and plotting;
- exportable to standard scientific Python formats;
- independent of pandas and xarray for core simulation.

## Decision

The core engine will return a small `SimulationResult` object that owns:

- scenario metadata;
- summary values;
- fixed-step timeline records;
- exhaustion events;
- recovery information.

`SimulationResult` will provide:

- `summary()`;
- `to_pandas()`;
- `to_xarray()`.

Core simulation must not depend on pandas or xarray as required runtime
dependencies. Conversion methods may import those packages lazily or maintain
lightweight optional dependencies.

The pandas representation is the reference tabular contract. The xarray
representation must contain equivalent values and metadata.

## Alternatives Considered

### Core depends on pandas

Advantages:

- simple timeline implementation;
- easy plotting and table export.

Disadvantages:

- heavier dependency for the entire library;
- less natural for machine and library integration;
- version-sensitive optional workflows become core behavior.

### Core depends on xarray

Advantages:

- strong multidimensional scientific metadata;
- natural environmental datasets.

Disadvantages:

- too complex for the v0.1 timeline;
- a larger dependency and learning surface;
- multi-payload dimensions are not required by the MVP.

### Custom CSV-only output

Advantages:

- zero additional dependencies;
- portable output.

Disadvantages:

- poor notebook workflow;
- no structured in-memory result;
- unnecessarily duplicates ecosystem conventions.

## Consequences

Positive:

- core logic remains simple;
- scientific users get familiar representations;
- package dependencies can grow progressively;
- plots can consume the same timeline data.

Costs:

- conversion implementations need matching tests;
- pandas and xarray column or dataset metadata must remain in sync;
- adding multi-payload dimensions requires a future API revision.

The timeline and summary contract in [public-api.md](../public-api.md) is
authoritative.
