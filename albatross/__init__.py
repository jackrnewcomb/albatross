"""Albatross marine deployment endurance and resource-margin simulation."""

from .config import load_scenario, load_scenarios
from .engine import simulate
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
from .plotting import plot_battery, plot_recovery_margin, plot_storage
from .results import SimulationResult
from .sweep import summarize_sweep, sweep

__version__ = "0.2.1"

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
    "SimulationResult",
    "simulate",
    "load_scenario",
    "load_scenarios",
    "sweep",
    "summarize_sweep",
    "plot_battery",
    "plot_storage",
    "plot_recovery_margin",
]
