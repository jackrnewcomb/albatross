from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class TimelineRecord:
    timestamp: datetime
    battery_remaining_wh: float
    battery_remaining_percent: float
    storage_remaining_mb: float
    storage_used_mb: float
    storage_remaining_percent: float
    power_w: float
    temperature_c: float
    payload_state: dict[str, str]
    data_produced_mb: float
    battery_exhaustion: bool
    storage_exhaustion: bool
    recovery_marker: bool


class SimulationResult:
    def __init__(
        self,
        *,
        scenario_name: str,
        deployment: datetime,
        scheduled_recovery: datetime,
        effective_recovery: datetime,
        timeline: list[TimelineRecord],
        first_limiting_resource: str | None,
        battery_exhaustion: datetime | None,
        storage_exhaustion: datetime | None,
        usable_capacity_wh: float,
        storage_discarded_mb: float = 0.0,
        recovery_margin_days: float,
        survives_recovery: bool,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.scenario_name = scenario_name
        self.deployment = deployment
        self.scheduled_recovery = scheduled_recovery
        self.effective_recovery = effective_recovery
        self.timeline = timeline
        self.first_limiting_resource = first_limiting_resource
        self.battery_exhaustion = battery_exhaustion
        self.storage_exhaustion = storage_exhaustion
        self.usable_capacity_wh = usable_capacity_wh
        self.storage_discarded_mb = storage_discarded_mb
        self.recovery_margin_days = recovery_margin_days
        self.survives_recovery = survives_recovery
        self.metadata = metadata or {}

    def summary(self) -> dict[str, Any]:
        final = self.timeline[-1] if self.timeline else None
        battery_remaining_wh = final.battery_remaining_wh if final else 0.0
        battery_remaining_percent = final.battery_remaining_percent if final else 0.0
        storage_remaining_mb = final.storage_remaining_mb if final else 0.0
        storage_used_mb = final.storage_used_mb if final else 0.0
        storage_remaining_percent = final.storage_remaining_percent if final else 0.0

        return {
            "scenario_name": self.scenario_name,
            "deployment": self.deployment,
            "scheduled_recovery": self.scheduled_recovery,
            "effective_recovery": self.effective_recovery,
            "first_limiting_resource": self.first_limiting_resource,
            "battery_exhaustion": self.battery_exhaustion,
            "storage_exhaustion": self.storage_exhaustion,
            "usable_capacity_wh": self.usable_capacity_wh,
            "battery_remaining_wh": battery_remaining_wh,
            "battery_remaining_percent": battery_remaining_percent,
            "storage_remaining_mb": storage_remaining_mb,
            "storage_used_mb": storage_used_mb,
            "storage_remaining_percent": storage_remaining_percent,
            "storage_discarded_mb": self.storage_discarded_mb,
            "recovery_margin_days": self.recovery_margin_days,
            "survives_recovery": self.survives_recovery,
        }

    def to_pandas(self) -> Any:
        try:
            import pandas as pd  # type: ignore[import-untyped]
        except ImportError as exc:
            raise ImportError(
                "pandas is required for to_pandas(); install the 'dataframes' extra"
            ) from exc

        columns = {
            "timestamp": [record.timestamp for record in self.timeline],
            "battery_remaining_wh": [record.battery_remaining_wh for record in self.timeline],
            "battery_remaining_percent": [
                record.battery_remaining_percent for record in self.timeline
            ],
            "storage_remaining_mb": [record.storage_remaining_mb for record in self.timeline],
            "storage_used_mb": [record.storage_used_mb for record in self.timeline],
            "storage_remaining_percent": [
                record.storage_remaining_percent for record in self.timeline
            ],
            "power_w": [record.power_w for record in self.timeline],
            "temperature_c": [record.temperature_c for record in self.timeline],
            "payload_state": [record.payload_state for record in self.timeline],
            "data_produced_mb": [record.data_produced_mb for record in self.timeline],
            "battery_exhaustion": [record.battery_exhaustion for record in self.timeline],
            "storage_exhaustion": [record.storage_exhaustion for record in self.timeline],
            "recovery_marker": [record.recovery_marker for record in self.timeline],
        }
        frame = pd.DataFrame(columns)
        frame.set_index("timestamp", drop=False, inplace=True)
        frame.attrs.update(self.metadata)
        return frame

    def to_xarray(self) -> Any:
        try:
            import xarray as xr
        except ImportError as exc:
            raise ImportError(
                "xarray is required for to_xarray(); install the 'dataframes' extra"
            ) from exc

        timestamps = [record.timestamp for record in self.timeline]
        data_vars = {
            "battery_remaining_wh": (
                ("timestamp",),
                [record.battery_remaining_wh for record in self.timeline],
                {"units": "Wh"},
            ),
            "battery_remaining_percent": (
                ("timestamp",),
                [record.battery_remaining_percent for record in self.timeline],
                {"units": "percent"},
            ),
            "storage_remaining_mb": (
                ("timestamp",),
                [record.storage_remaining_mb for record in self.timeline],
                {"units": "MB"},
            ),
            "storage_used_mb": (
                ("timestamp",),
                [record.storage_used_mb for record in self.timeline],
                {"units": "MB"},
            ),
            "storage_remaining_percent": (
                ("timestamp",),
                [record.storage_remaining_percent for record in self.timeline],
                {"units": "percent"},
            ),
            "power_w": (
                ("timestamp",),
                [record.power_w for record in self.timeline],
                {"units": "W"},
            ),
            "temperature_c": (
                ("timestamp",),
                [record.temperature_c for record in self.timeline],
                {"units": "C"},
            ),
            "payload_state": (
                ("timestamp",),
                [record.payload_state for record in self.timeline],
            ),
            "data_produced_mb": (
                ("timestamp",),
                [record.data_produced_mb for record in self.timeline],
                {"units": "MB"},
            ),
            "battery_exhaustion": (
                ("timestamp",),
                [record.battery_exhaustion for record in self.timeline],
            ),
            "storage_exhaustion": (
                ("timestamp",),
                [record.storage_exhaustion for record in self.timeline],
            ),
            "recovery_marker": (
                ("timestamp",),
                [record.recovery_marker for record in self.timeline],
            ),
        }
        dataset = xr.Dataset(data_vars, coords={"timestamp": timestamps})
        dataset.attrs.update(self.metadata)
        return dataset
