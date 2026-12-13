"""Albatross marine deployment endurance and resource-margin simulation."""

from .models import (
    Battery,
    ConstantTemperature,
    FixedMooring,
    IntervalSchedule,
    Payload,
    PayloadState,
    Scenario,
    ScenarioValidationError,
    Storage,
    TemperatureSeries,
)

__version__ = "0.1.0"

__all__ = [
    "Battery",
    "ConstantTemperature",
    "FixedMooring",
    "IntervalSchedule",
    "Payload",
    "PayloadState",
    "Scenario",
    "ScenarioValidationError",
    "Storage",
    "TemperatureSeries",
]
