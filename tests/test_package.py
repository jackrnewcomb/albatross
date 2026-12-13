from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import albatross


def test_package_version() -> None:
    assert albatross.__version__ == "0.1.0"


def make_scenario() -> albatross.Scenario:
    return albatross.Scenario(
        name="validation-test",
        deployment=datetime(2026, 1, 1, tzinfo=timezone.utc),
        scheduled_recovery=datetime(2026, 1, 2, tzinfo=timezone.utc),
        time_step=timedelta(hours=1),
        platform=albatross.FixedMooring(
            temperature=albatross.ConstantTemperature(8.0)
        ),
        battery=albatross.Battery(
            capacity_ah=40.0,
            nominal_voltage_v=12.0,
            temperature_derating={8.0: 0.90},
        ),
        storage=albatross.Storage(capacity_mb=1000.0),
        payloads=[
            albatross.Payload(
                name="ctd",
                states={
                    "idle": albatross.PayloadState(current_a=0.020),
                    "active": albatross.PayloadState(
                        current_a=0.250,
                        data_mb_per_sample=5.0,
                    ),
                },
                schedule=albatross.IntervalSchedule(
                    interval=timedelta(hours=1),
                    active_duration=timedelta(minutes=2),
                ),
            )
        ],
    )


def test_valid_scenario_constructs() -> None:
    make_scenario()


def test_naive_deployment_is_rejected() -> None:
    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[SCENARIO_TIMESTAMP_NAIVE\]",
    ):
        scenario = make_scenario()
        albatross.Scenario(
            **{
                **scenario.__dict__,
                "deployment": datetime(2026, 1, 1),
            }
        )


def test_negative_payload_current_is_rejected() -> None:
    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[PAYLOAD_CURRENT_NOT_POSITIVE\]",
    ):
        albatross.PayloadState(current_a=-0.1)


def test_schedule_cannot_exceed_interval() -> None:
    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[SCHEDULE_DURATION_INVALID\]",
    ):
        albatross.IntervalSchedule(
            interval=timedelta(minutes=30),
            startup_duration=timedelta(minutes=20),
            active_duration=timedelta(minutes=20),
        )


def test_ctd_reaches_storage_exhaustion_at_200_hours() -> None:
    result = albatross.simulate(make_scenario())
    summary = result.summary()

    assert summary["first_limiting_resource"] == "storage"
    assert summary["storage_exhaustion"] == (
        datetime(2026, 1, 9, 8, tzinfo=timezone.utc)
    )
    assert summary["usable_capacity_wh"] == pytest.approx(432.0)
    assert summary["battery_remaining_wh"] > 0


def test_simulation_result_has_contract_timeline_columns() -> None:
    timeline = albatross.simulate(make_scenario()).to_pandas()

    assert timeline["timestamp"].dt.tz is not None
    assert len(timeline) == 200
    assert timeline.iloc[-1]["storage_remaining_mb"] == pytest.approx(0.0)


def test_passive_acoustic_is_storage_limited() -> None:
    scenario = make_scenario()
    passive = albatross.Payload(
        name="passive-acoustic",
        states={
            "sleep": albatross.PayloadState(current_a=0.0128),
            "startup": albatross.PayloadState(current_a=0.100),
            "active": albatross.PayloadState(
                current_a=0.320,
                data_mb_per_s=0.384,
            ),
        },
        schedule=albatross.IntervalSchedule(
            interval=timedelta(hours=1),
            startup_duration=timedelta(minutes=2),
            active_duration=timedelta(minutes=10),
            startup_state="startup",
            active_state="active",
            idle_state="sleep",
        ),
    )
    scenario = albatross.Scenario(
        name="passive-acoustic",
        deployment=scenario.deployment,
        scheduled_recovery=datetime(2026, 1, 31, tzinfo=timezone.utc),
        time_step=timedelta(hours=1),
        recovery_delay_days=3,
        platform=albatross.FixedMooring(
            temperature=albatross.ConstantTemperature(4.0)
        ),
        battery=albatross.Battery(
            capacity_ah=100.0,
            nominal_voltage_v=12.0,
            temperature_derating={4.0: 0.80},
        ),
        storage=albatross.Storage(capacity_mb=8000.0),
        payloads=[passive],
    )

    result = albatross.simulate(scenario)
    summary = result.summary()

    assert summary["usable_capacity_wh"] == pytest.approx(960.0)
    assert summary["first_limiting_resource"] == "storage"
    assert summary["storage_exhaustion"] == (
        datetime(2026, 1, 2, 11, tzinfo=timezone.utc)
    )


def ctd_yaml() -> str:
    return """
name: ctd-example
time_step: "1h"
deployment: "2026-04-01T00:00:00Z"
scheduled_recovery: "2026-05-31T00:00:00Z"
recovery_delay_days: 0
platform:
  type: fixed_mooring
  temperature:
    type: constant
    temperature_c: 8
battery:
  capacity_ah: 40
  nominal_voltage_v: 12
  temperature_derating:
    "8": 0.90
  self_discharge_per_day: 0
storage:
  capacity_mb: 1000
  discard_overflow: false
payloads:
  - name: ctd
    states:
      idle:
        current_a: 0.020
      active:
        current_a: 0.250
        data_mb_per_sample: 5
    schedule:
      interval: "1h"
      startup_duration: "0m"
      active_duration: "2m"
"""


def test_load_yaml_scenario(tmp_path: Path) -> None:
    path = tmp_path / "ctd.yaml"
    path.write_text(ctd_yaml(), encoding="utf-8")

    scenario = albatross.load_scenario(path)

    assert scenario.name == "ctd-example"
    assert scenario.time_step == timedelta(hours=1)
    assert scenario.deployment.tzinfo is not None
    assert scenario.payloads[0].schedule.active_duration == timedelta(minutes=2)


def test_load_json_and_python_representations_match(tmp_path: Path) -> None:
    yaml_path = tmp_path / "ctd.yaml"
    yaml_path.write_text(ctd_yaml(), encoding="utf-8")
    yaml_result = albatross.simulate(albatross.load_scenario(yaml_path)).summary()

    json_path = tmp_path / "ctd.json"
    json_path.write_text(
        """
{
  "name": "ctd-example",
  "time_step": "1h",
  "deployment": "2026-04-01T00:00:00Z",
  "scheduled_recovery": "2026-05-31T00:00:00Z",
  "recovery_delay_days": 0,
  "platform": {
    "type": "fixed_mooring",
    "temperature": {"type": "constant", "temperature_c": 8}
  },
  "battery": {
    "capacity_ah": 40,
    "nominal_voltage_v": 12,
    "temperature_derating": {"8": 0.90},
    "self_discharge_per_day": 0
  },
  "storage": {"capacity_mb": 1000, "discard_overflow": false},
  "payloads": [{
    "name": "ctd",
    "states": {
      "idle": {"current_a": 0.020},
      "active": {"current_a": 0.250, "data_mb_per_sample": 5}
    },
    "schedule": {
      "interval": "1h",
      "startup_duration": "0m",
      "active_duration": "2m"
    }
  }]
}
""",
        encoding="utf-8",
    )
    json_result = albatross.simulate(albatross.load_scenario(json_path)).summary()

    assert json_result["usable_capacity_wh"] == pytest.approx(
        yaml_result["usable_capacity_wh"]
    )
    assert json_result["first_limiting_resource"] == "storage"


def test_duplicate_yaml_key_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.yaml"
    path.write_text(ctd_yaml() + "\nname: duplicate\n", encoding="utf-8")

    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[CONFIG_DUPLICATE_KEY\]",
    ):
        albatross.load_scenario(path)


def test_unknown_yaml_field_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "unknown.yaml"
    path.write_text(
        ctd_yaml().replace(
            "name: ctd-example",
            "unexpected: true\nname: ctd-example",
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[CONFIG_UNKNOWN_FIELD\]",
    ):
        albatross.load_scenario(path)


def test_naive_loader_timestamp_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "naive.yaml"
    path.write_text(
        ctd_yaml().replace(
            "deployment: \"2026-04-01T00:00:00Z\"",
            "deployment: \"2026-04-01T00:00:00\"",
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[SCENARIO_TIMESTAMP_NAIVE\]",
    ):
        albatross.load_scenario(path)


def test_load_scenarios_accepts_yaml_list(tmp_path: Path) -> None:
    path = tmp_path / "scenarios.yaml"
    path.write_text(f"- {ctd_yaml().strip().replace(chr(10), chr(10) + '  ')}", encoding="utf-8")

    scenarios = albatross.load_scenarios(path)

    assert len(scenarios) == 1
