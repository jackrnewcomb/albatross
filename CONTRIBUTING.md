# Contributing

## Development setup

```bash
python -m pip install -e ".[dev]"
pre-commit install
```

## Workflow

1. Open or find an issue before a substantial change.
2. Keep changes focused and align them with the MVP scope.
3. Add or update tests for numerical, API, configuration, or result behavior.
4. Add executable documentation for new user workflows.
5. Run the local checks before opening a pull request.

## Local checks

```bash
pytest
ruff check .
ruff format --check .
mypy marinesim
python -m build
```

## Numerical changes

Numerical changes must include:

- a worked or analytically solvable test;
- the formula or model used;
- units and tolerance;
- an updated worked example when published expectations change;
- a clear explanation of uncertainty or limitations.

Do not tune an instrument profile only from a single unrepresentative result.
Instrument profiles should identify assumptions and sources.

## Pull requests

Pull requests should describe:

- the problem or user need;
- the implementation and alternatives considered;
- tests and validation evidence;
- affected public API or output fields;
- any new limitations or compatibility risks.
