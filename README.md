# albatross

`albatross` is an open-source Python library for estimating marine deployment
endurance and resource margins.

The MVP answers a focused question: for a fixed moored instrument deployment,
how long can the system operate before battery or storage becomes the limiting
resource?

## MVP scope

- fixed and moored platforms;
- coulomb-counting battery estimates;
- temperature capacity multipliers;
- payload duty cycles;
- battery and storage exhaustion;
- fixed recovery delays;
- deterministic scenario sweeps;
- minimum/nominal/maximum recovery-margin summaries;
- optional battery, storage, and recovery-margin plots;
- YAML/JSON and Python configuration;
- pandas and xarray result export.

Gliders, vessel routing, probabilistic weather, hydrodynamics, and ecological
data-yield forecasts are future charter goals rather than MVP features.

## Installation

Install the published distribution:

```bash
python -m pip install albatross-marine
```

For optional plotting helpers:

```bash
python -m pip install "albatross-marine[plotting]"
```

For development from a source checkout:

```bash
python -m pip install -e ".[dev]"
```

## Quick start

```python
import albatross as ms

scenario = ms.load_scenario("scenario.yaml")
result = ms.simulate(scenario)

print(result.summary())
result.to_pandas().head()
```

## Documentation

- [Product charter](doc/charter.md)
- [MVP specification](doc/mvp.md)
- [Worked scenarios](doc/scenarios.md)
- [Public API](doc/public-api.md)
- [v0.2 plan](doc/v0.2-plan.md)
- [Changelog](CHANGELOG.md)
- [Synthetic benchmark](doc/benchmarks/v0.2-synthetic-battery-storage.md)
- [Validation plan](doc/validation-plan.md)
- [Architecture decisions](doc/adr/)

## Important limitations

V0.1 battery results are estimates based on declared capacity, temperature
derating, and duty-cycle assumptions. They are not measured state-of-charge
predictions or a substitute for manufacturer discharge testing.

The v0.1 recovery margin is based on a fixed delay. It does not model weather
probability, vessel availability, transit, route safety, or operations cost.

## Development status

The v0.2 implementation and analytical test suite are in place. A versioned
synthetic benchmark verifies the declared model and assumptions, while empirical
validation against a real deployment or public benchmark remains follow-up work.
The project does not present coulomb counting as measured state-of-charge
prediction. See the [validation plan](doc/validation-plan.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions should include tests or
executable examples for numerical, API, and configuration changes.

## License

`albatross` is licensed under the MIT License. See [LICENSE](LICENSE).
