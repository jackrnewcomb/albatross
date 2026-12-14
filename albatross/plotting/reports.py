from __future__ import annotations

from typing import Any

from ..results import SimulationResult


def _axes(ax: Any | None, title: str, ylabel: str) -> Any:
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ImportError(
            "Matplotlib is required for plotting; install 'albatross-marine[plotting]'"
        ) from exc

    if ax is None:
        _, ax = plt.subplots()
    ax.set_title(title)
    ax.set_xlabel("Time")
    ax.set_ylabel(ylabel)
    ax.grid(True, alpha=0.3)
    return ax


def plot_battery(result: SimulationResult, *, ax: Any | None = None) -> Any:
    """Plot estimated battery energy remaining over time and return the axes."""
    axes = _axes(ax, f"{result.scenario_name}: battery", "Battery remaining (Wh)")
    timestamps = [record.timestamp for record in result.timeline]
    remaining = [record.battery_remaining_wh for record in result.timeline]
    axes.plot(timestamps, remaining, label="Battery remaining")
    if result.battery_exhaustion is not None:
        axes.axvline(
            result.battery_exhaustion,
            color="tab:red",
            linestyle="--",
            label="Battery exhaustion",
        )
    axes.legend()
    return axes


def plot_storage(result: SimulationResult, *, ax: Any | None = None) -> Any:
    """Plot storage remaining over time and return the axes."""
    axes = _axes(ax, f"{result.scenario_name}: storage", "Storage remaining (MB)")
    timestamps = [record.timestamp for record in result.timeline]
    remaining = [record.storage_remaining_mb for record in result.timeline]
    axes.plot(timestamps, remaining, label="Storage remaining")
    if result.storage_exhaustion is not None:
        axes.axvline(
            result.storage_exhaustion,
            color="tab:red",
            linestyle="--",
            label="Storage exhaustion",
        )
    axes.legend()
    return axes


def plot_recovery_margin(result: SimulationResult, *, ax: Any | None = None) -> Any:
    """Plot recovery margin relative to zero and return the axes."""
    axes = _axes(ax, f"{result.scenario_name}: recovery margin", "Scenario")
    margin = result.recovery_margin_days
    color = "tab:green" if margin >= 0 else "tab:red"
    axes.barh([result.scenario_name], [margin], color=color)
    axes.axvline(0.0, color="black", linewidth=0.8)
    axes.set_xlabel("Recovery margin (days)")
    axes.set_ylabel("")
    return axes
