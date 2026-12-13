# Marine Deployment & Survey Logistics Simulator

## Working Title

`marinesim` or `pelagicsim`

## Charter

This charter defines the long-term vision for the project. It is not a release specification. The first implementation should follow the narrowly scoped [MVP specification](mvp.md); this charter describes the product that may grow from that foundation over the project's lifetime.

## 1. Vision

Build an open-source, transparent Python library for planning and stress-testing ocean deployments and field surveys before leaving the dock.

The project should let users model the coupled resources and constraints that determine whether a mission succeeds: instrument power, storage, duty cycles, environmental forcing, platform behavior, recovery conditions, and vessel logistics. It should replace isolated spreadsheets and tribal knowledge with reproducible scenario sweeps and quantitative feasibility assessments.

The core principle is transparent simulation: users must be able to inspect assumptions, state transitions, and failure triggers. The project should not hide important calculations behind opaque machine-learning models or imply that estimated outcomes are more certain than their inputs.

## 2. Long-Term Problem

Marine fieldwork is expensive and unforgiving. Vessel days, small-boat charters, dive operations, and recovery windows cost significant funds, while deployments may operate unattended for weeks or months.

Mission failure is commonly the result of coupled factors rather than one isolated defect:

- cold water changes battery availability;
- high noise or fouling changes sampling needs;
- duty cycles exceed storage or transmission limits;
- weather and vessel schedules delay recovery;
- payloads compete for power, bandwidth, or processing capacity;
- instruments require state-dependent startup, warm-up, sampling, writing, or transmission behavior.

These conditions make it difficult to determine whether a deployment is feasible and what assumptions have the greatest effect on mission success.

The intended project should help teams move from nominal calculations toward explicit, repeatable risk assessments.

## 3. Broad Product Scope

Over its lifetime, the project should provide a composable library covering the following domains.

### 3.1 Platforms

Support representations of:

- fixed moorings;
- bottom landers;
- drifting buoys;
- profiling floats;
- powered and unpowered gliders;
- surface and underwater vessels;
- generic custom platforms.

Later models may include platform motion, depth, position, navigation, route constraints, and mission-state transitions.

### 3.2 Power and Energy

Support increasingly realistic power modeling:

- battery chemistry and pack configuration;
- voltage and capacity behavior;
- temperature-dependent derating;
- self-discharge and aging;
- load-dependent discharge characteristics;
- power buses and voltage rails;
- renewable charging;
- rechargeable and primary energy sources;
- shared payload budgets;
- solar, thermal, fuel, and tethered power where applicable.

The library should support both simple transparent estimates and more detailed models supplied or validated by users.

### 3.3 Sensors and Payloads

Support composable payload models for:

- passive acoustic recorders;
- acoustic telemetry receivers;
- CTDs and ADCPs;
- optical sensors;
- passive and active acoustic instruments;
- cameras;
- satellite and radio transmitters;
- controllers and autonomous processors;
- custom instruments.

Models should represent sleep, idle, startup, sampling, processing, writing, transmitting, and failure states. Instrument-specific profiles should remain user-visible and independently verifiable.

### 3.4 Data and Storage

Support mission data planning:

- data-generation rates;
- duty cycles and data buffers;
- compression and processing;
- storage media and capacity;
- overwrite and discard behavior;
- file rollover;
- transmission bandwidth;
- acoustic or satellite links;
- data-yield estimates;
- event detection and sampling blind spots.

### 3.5 Environmental Forcing

Support environmental conditions from scalar values, local files, public datasets, and generated scenarios:

- temperature profiles;
- sea state and wave conditions;
- currents;
- wind and weather windows;
- ambient noise;
- pressure and depth;
- light and turbidity;
- biofouling and degradation;
- seasonal and regional forcing.

Public-data adapters should remain optional and separately maintained from the simulation core.

### 3.6 Deployment and Recovery Logistics

Support:

- deployment and recovery windows;
- vessel availability;
- transit and station time;
- safe operating limits;
- weather delay distributions;
- acoustic release and recovery behavior;
- route constraints;
- fuel and crew constraints;
- mission calendar conflicts;
- cost and ship-time estimates.

### 3.7 Scenario Analysis

The library should support:

- nominal and conservative scenarios;
- deterministic historical traces;
- parameter sweeps;
- uncertainty distributions;
- historical weather years;
- Monte Carlo simulations where uncertainty is explicit;
- sensitivity analysis;
- event and failure reporting;
- comparison with measured deployments;
- export to standard scientific Python formats.

## 4. Intended Audience

The primary audience is the marine field and research community:

- marine biologists and bioacousticians;
- physical and biological oceanographers;
- field engineers and lab technicians;
- mooring and autonomous-platform operators;
- ship and expedition planners;
- principal investigators;
- grant and proposal teams;
- conservation and monitoring programs;
- instrument manufacturers and integrators.

The product should serve both technical and scientific users. Field engineers need detailed, inspectable models. Scientists need straightforward configuration and defensible plots. PIs and program managers need summaries that communicate assumptions, uncertainty, and feasibility.

The project should provide a learning curve suited to Python-capable users while avoiding unnecessary complexity for single-mission planning.

## 5. Key Workflows

The full product should eventually support workflows such as:

1. estimating duty-cycle tradeoffs against endurance;
2. stress-testing recovery delays with weather and vessel constraints;
3. comparing shared payload budgets on a mooring or vehicle;
4. forecasting battery, storage, and telemetry limits;
5. estimating the fraction of target events captured;
6. selecting platform, instrument, and mission configurations;
7. validating assumptions against prior deployments;
8. generating proposal-ready feasibility and sensitivity plots;
9. comparing candidate mission plans across public environmental records;
10. defining reusable instrument, platform, and environment profiles.

## 6. Design Principles

### 6.1 Transparent Core

Every state transition and resource calculation must be inspectable and reproducible. Deterministic traces and historical conditions should produce identical results for identical inputs.

### 6.2 Assumptions Made Explicit

The library should distinguish measured, specified, estimated, and synthetic values. Reports should identify uncertain parameters and avoid presenting nominal outcomes as guaranteed predictions.

### 6.3 Composable Models

Platforms, power sources, payloads, environments, storage, and logistics should be separate interfaces that can be combined. The core should not require one monolithic mission definition.

### 6.4 Progressive Complexity

A common question should require only a few lines or a small configuration file. Detailed models should remain available for advanced users without complicating beginner workflows.

### 6.5 Scientific Interoperability

The library should use familiar Python scientific formats and conventions, including pandas, xarray, NumPy, matplotlib, and standard unit-aware workflows where practical.

### 6.6 Declarative and Reusable Scenarios

YAML/JSON or equivalent scenario definitions should make deployments reproducible and shareable. Named profiles for instruments, platforms, environments, and logistics should be reusable across scenarios.

### 6.7 Scenario-Based Risk

The product should emphasize scenario sweeps and sensitivity analysis instead of single-point estimates. Where probabilities are used, the source and limitations of the underlying distribution must be visible.

### 6.8 Validation Before Precision

Models should be released only when their behavior can be tested and, where possible, compared with instrument specifications or deployment records. A simpler validated model is preferable to a complex model with unsupported assumptions.

## 7. Data and Ecosystem Strategy

The project should grow through composable, optionally maintained integrations:

- instrument manufacturers and operator profiles;
- NOAA NDBC and other oceanographic observations;
- Argo and temperature-profile datasets;
- historical weather and sea-state records;
- public mooring and deployment records;
- academic and community benchmark examples;
- shared instrument and battery profiles;
- conversion tools for existing spreadsheet workflows.

These integrations must not be dependencies of the core simulation engine. External data and models should have clear provenance and licensing.

## 8. Community and Governance

The project should be:

- open source;
- permissively licensed;
- accessible to first-time contributors;
- documented with worked, executable examples;
- tested against measurable scenarios;
- cautious about instrument-specific claims;
- respectful of the cost and uncertainty of real marine operations.

Instrument profiles and environmental datasets should ideally include provenance, units, tested assumptions, maintainers, and version history. Contributions that improve scientific validity should be expected to include tests or reference material.

## 9. Long-Term Measures of Success

The project should be considered successful when it can demonstrate that it:

- prevents avoidable deployment failures;
- reduces planning time;
- improves the reproducibility of mission budgets;
- makes assumptions visible;
- provides useful uncertainty and sensitivity estimates;
- supports real shared instrument and platform profiles;
- is adopted by multiple independent labs or organizations;
- can be cited or reproduced in grant proposals and field reports;
- remains understandable and inspectable as it becomes more sophisticated.

## 10. Product Roadmap

The roadmap should follow evidence from real users rather than an attempt to simulate every marine system from the start.

### Phase 1: Mission Endurance

Deliver a validated fixed-mooring battery and storage simulator with duty-cycle and temperature scenarios.

### Phase 2: Public-Data and Recovery Inputs

Add external environmental loaders, historical traces, and fixed or scenario-based recovery delays.

### Phase 3: Multi-Payload Missions

Add shared batteries, buses, multi-instrument payloads, transmission, storage, and startup behavior.

### Phase 4: Stochastic Risk

Add uncertainty distributions, historical weather scenarios, Monte Carlo analysis, and sensitivity reporting.

### Phase 5: Platform and Logistics Expansion

Add gliders, drifters, landers, route constraints, vessel availability, and weather-window planning.

### Phase 6: Data-Yield and Ecological Planning

Add event detection, environmental blind spots, biofouling, degradation, and estimated biological or geophysical data yield.

Each phase should remain modular and backward compatible. The MVP scope and acceptance criteria are maintained separately in [mvp.md](mvp.md).
