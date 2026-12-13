from datetime import datetime, timedelta, timezone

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
