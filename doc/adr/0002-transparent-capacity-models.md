# ADR 0002: Transparent Capacity Models

- Status: Accepted
- Date: 2026-12-13

## Context

Battery and storage behavior are central to the MVP. Real battery behavior
depends on chemistry, load, voltage, impedance, temperature, aging, and
manufacturer testing. A model that presents a simple capacity calculation as
an exact state-of-charge predictor would be misleading.

## Decision

The MVP will use a visible coulomb-counting model:

```text
energy_wh = voltage_v * current_a * elapsed_hours
remaining_wh = remaining_wh - energy_wh
```

The battery configuration uses an amp-hour capacity and nominal voltage.
Temperature derating is an explicit capacity multiplier or interpolation curve.
Self-discharge is a visible fractional daily reduction.

The library will label the result `estimated battery-state percentage` rather
than presenting it as measured state of charge.

Storage uses a straightforward capacity and data-production model:

```text
storage_used_mb = storage_used_mb + data_produced_mb
storage_remaining_mb = capacity_mb - storage_used_mb
```

## Alternatives Considered

### Black-box discharge curves

Advantages:

- potentially more realistic;
- can represent voltage-dependent behavior.

Disadvantages:

- requires substantial instrument and chemistry data;
- difficult to validate in v0.1;
- can imply false precision;
- adds dependencies and configuration complexity.

### Power-allocation or model-predictive control

Advantages:

- could optimize mission decisions;
- supports advanced battery management.

Disadvantages:

- beyond a deployment estimate;
- requires control, network, and weather assumptions;
- not needed to solve the MVP problem.

## Consequences

Positive:

- calculations are auditable;
- worked examples can be verified analytically;
- users can supply temperature curves and instrument profiles;
- future battery models can be introduced behind an explicit interface.

Costs:

- voltage sag and load-dependent battery behavior are not modeled;
- cold-temperature behavior is only represented by the supplied multiplier;
- aging and recharge are not modeled;
- manufacturer discharge tests remain the ground-truth source for real systems.

All reports and documentation must state that v0.1 battery results are
estimates based on configured assumptions.
