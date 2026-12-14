import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import albatross


def test_package_version() -> None:
    assert albatross.__version__ == "0.2.1"


def make_scenario() -> albatross.Scenario:
    return albatross.Scenario(
        name="validation-test",
        deployment=datetime(2026, 1, 1, tzinfo=timezone.utc),
        scheduled_recovery=datetime(2026, 1, 2, tzinfo=timezone.utc),
        time_step=timedelta(hours=1),
        platform=albatross.FixedMooring(temperature=albatross.ConstantTemperature(8.0)),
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


def test_fixed_mooring_rejects_unsupported_temperature_source() -> None:
    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"platform\.temperature: must be a ConstantTemperature or TemperatureSeries "
        r"\[CONFIG_TYPE_INVALID\]",
    ):
        albatross.FixedMooring(temperature=object())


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
    assert summary["storage_exhaustion"] == (datetime(2026, 1, 9, 8, tzinfo=timezone.utc))
    assert summary["usable_capacity_wh"] == pytest.approx(432.0)
    assert summary["battery_remaining_wh"] > 0


def test_simulation_result_has_contract_timeline_columns() -> None:
    result = albatross.simulate(make_scenario())
    timeline = result.to_pandas()

    assert timeline["timestamp"].dt.tz is not None
    assert timeline.index.name == "timestamp"
    assert timeline.index.tolist() == timeline["timestamp"].tolist()
    assert len(timeline) == 200
    assert set(timeline.columns) == {
        "timestamp",
        "battery_remaining_wh",
        "battery_remaining_percent",
        "storage_remaining_mb",
        "storage_used_mb",
        "storage_remaining_percent",
        "power_w",
        "temperature_c",
        "payload_state",
        "data_produced_mb",
        "battery_exhaustion",
        "storage_exhaustion",
        "recovery_marker",
    }
    assert timeline.iloc[-1]["storage_remaining_mb"] == pytest.approx(0.0)
    assert timeline["battery_remaining_percent"].between(0.0, 100.0).all()
    assert timeline["storage_remaining_percent"].between(0.0, 100.0).all()
    assert timeline.iloc[-1]["storage_exhaustion"]
    assert timeline["recovery_marker"].sum() == 1

    dataset = result.to_xarray()
    assert "timestamp" in dataset.coords
    assert dataset.sizes["timestamp"] == len(timeline)
    assert list(dataset.indexes["timestamp"]) == timeline.index.tolist()
    assert dataset["battery_remaining_wh"].attrs["units"] == "Wh"
    assert dataset.attrs == result.metadata
    assert timeline.attrs == result.metadata
    for column in (
        "battery_remaining_wh",
        "storage_remaining_mb",
        "storage_used_mb",
        "power_w",
        "data_produced_mb",
    ):
        assert list(dataset[column].values) == pytest.approx(list(timeline[column].values))


def _constant_load_scenario(
    *,
    battery_capacity_ah: float,
    storage_capacity_mb: float = 1000.0,
    data_mb_per_sample: float = 0.0,
    scheduled_recovery: datetime = datetime(2026, 1, 2, tzinfo=timezone.utc),
    recovery_delay_days: float = 0.0,
    discard_overflow: bool = False,
) -> albatross.Scenario:
    return albatross.Scenario(
        name="constant-load",
        deployment=datetime(2026, 1, 1, tzinfo=timezone.utc),
        scheduled_recovery=scheduled_recovery,
        recovery_delay_days=recovery_delay_days,
        time_step=timedelta(hours=1),
        platform=albatross.FixedMooring(temperature=albatross.ConstantTemperature(10.0)),
        battery=albatross.Battery(
            capacity_ah=battery_capacity_ah,
            nominal_voltage_v=12.0,
            temperature_derating={10.0: 1.0},
        ),
        storage=albatross.Storage(
            capacity_mb=storage_capacity_mb,
            discard_overflow=discard_overflow,
        ),
        payloads=[
            albatross.Payload(
                name="constant-load",
                states={
                    "idle": albatross.PayloadState(current_a=0.0),
                    "active": albatross.PayloadState(
                        current_a=1.0,
                        data_mb_per_sample=data_mb_per_sample,
                    ),
                },
                schedule=albatross.IntervalSchedule(
                    interval=timedelta(hours=1),
                    active_duration=timedelta(hours=1),
                ),
            )
        ],
    )


def test_battery_only_exhaustion() -> None:
    result = albatross.simulate(_constant_load_scenario(battery_capacity_ah=1.0))
    summary = result.summary()

    assert summary["first_limiting_resource"] == "battery"
    assert summary["battery_exhaustion"] == datetime(2026, 1, 1, 1, tzinfo=timezone.utc)
    assert summary["storage_exhaustion"] is None
    assert summary["storage_remaining_mb"] > 0.0
    assert summary["survives_recovery"] is False


def test_simultaneous_exhaustion_prefers_battery() -> None:
    result = albatross.simulate(
        _constant_load_scenario(
            battery_capacity_ah=1.0,
            storage_capacity_mb=5.0,
            data_mb_per_sample=5.0,
        )
    )
    summary = result.summary()

    assert summary["battery_exhaustion"] == summary["storage_exhaustion"]
    assert summary["first_limiting_resource"] == "battery"


def test_storage_overflow_discards_data_and_continues_to_battery_limit() -> None:
    result = albatross.simulate(
        _constant_load_scenario(
            battery_capacity_ah=2.0,
            storage_capacity_mb=5.0,
            data_mb_per_sample=5.0,
            discard_overflow=True,
        )
    )
    summary = result.summary()

    assert summary["first_limiting_resource"] == "battery"
    assert summary["battery_exhaustion"] == datetime(2026, 1, 1, 2, tzinfo=timezone.utc)
    assert summary["storage_exhaustion"] is None
    assert summary["storage_remaining_mb"] == pytest.approx(0.0)
    assert summary["storage_discarded_mb"] == pytest.approx(5.0)
    assert result.metadata["storage_overflow_policy"] == "discard overflow"


def test_storage_overflow_does_not_add_discarded_data_without_overflow() -> None:
    result = albatross.simulate(
        _constant_load_scenario(
            battery_capacity_ah=2.0,
            storage_capacity_mb=100.0,
            data_mb_per_sample=5.0,
            discard_overflow=True,
        )
    )
    summary = result.summary()

    assert summary["storage_exhaustion"] is None
    assert summary["storage_discarded_mb"] == pytest.approx(0.0)


def test_battery_then_storage_first_limit_stays_battery() -> None:
    result = albatross.simulate(
        _constant_load_scenario(
            battery_capacity_ah=1.0,
            storage_capacity_mb=5.0,
            data_mb_per_sample=10.0,
        )
    )
    summary = result.summary()

    assert summary["battery_exhaustion"] == datetime(2026, 1, 1, 1, tzinfo=timezone.utc)
    assert summary["storage_exhaustion"] == datetime(2026, 1, 1, 1, tzinfo=timezone.utc)
    assert summary["first_limiting_resource"] == "battery"


def test_storage_then_battery_first_limit_stays_storage() -> None:
    result = albatross.simulate(
        _constant_load_scenario(
            battery_capacity_ah=2.0,
            storage_capacity_mb=5.0,
            data_mb_per_sample=5.0,
        )
    )
    summary = result.summary()

    assert summary["storage_exhaustion"] == datetime(2026, 1, 1, 1, tzinfo=timezone.utc)
    assert summary["battery_exhaustion"] is None
    assert summary["first_limiting_resource"] == "storage"
    assert summary["battery_remaining_wh"] == pytest.approx(12.0)


def test_storage_then_battery_no_capacity_is_negative() -> None:
    result = albatross.simulate(
        _constant_load_scenario(
            battery_capacity_ah=2.0,
            storage_capacity_mb=5.0,
            data_mb_per_sample=5.0,
        )
    )
    timeline = result.to_pandas()

    assert (timeline["battery_remaining_wh"] >= 0.0).all()
    assert (timeline["storage_remaining_mb"] >= 0.0).all()


@pytest.mark.parametrize(
    ("battery_capacity_ah", "expected_margin_days", "survives_recovery"),
    [(600.0, -6.0, False), (840.0, 4.0, True)],
)
def test_recovery_margin_uses_first_exhaustion(
    battery_capacity_ah: float,
    expected_margin_days: float,
    survives_recovery: bool,
) -> None:
    scenario = _constant_load_scenario(
        battery_capacity_ah=battery_capacity_ah,
        scheduled_recovery=datetime(2026, 1, 30, tzinfo=timezone.utc),
        recovery_delay_days=2.0,
    )

    summary = albatross.simulate(scenario).summary()

    assert summary["effective_recovery"] == datetime(2026, 2, 1, tzinfo=timezone.utc)
    assert summary["recovery_margin_days"] == pytest.approx(expected_margin_days)
    assert summary["survives_recovery"] is survives_recovery


def test_temperature_derating_is_conservative_when_temperature_warms() -> None:
    deployment = datetime(2026, 1, 1, tzinfo=timezone.utc)
    scenario = albatross.Scenario(
        name="changing-temperature",
        deployment=deployment,
        scheduled_recovery=deployment + timedelta(hours=3),
        time_step=timedelta(hours=1),
        platform=albatross.FixedMooring(
            temperature=albatross.TemperatureSeries(
                timestamps=[
                    deployment,
                    deployment + timedelta(hours=1),
                    deployment + timedelta(hours=2),
                ],
                temperature_c=[10.0, 0.0, 10.0],
            )
        ),
        battery=albatross.Battery(
            capacity_ah=10.0,
            nominal_voltage_v=12.0,
            temperature_derating={0.0: 0.5, 10.0: 1.0},
        ),
        storage=albatross.Storage(capacity_mb=1000.0),
        payloads=[],
    )

    result = albatross.simulate(scenario)
    timeline = result.to_pandas()

    assert list(timeline["temperature_c"]) == [10.0, 0.0, 10.0]
    assert list(timeline["battery_remaining_wh"]) == pytest.approx([120.0, 60.0, 60.0])
    assert "warming does not restore" in result.metadata["temperature_derating_policy"]


def test_temperature_series_is_interpolated_at_each_step_start() -> None:
    deployment = datetime(2026, 1, 1, tzinfo=timezone.utc)
    scenario = albatross.Scenario(
        name="interpolated-temperature",
        deployment=deployment,
        scheduled_recovery=deployment + timedelta(hours=2),
        time_step=timedelta(hours=1),
        platform=albatross.FixedMooring(
            temperature=albatross.TemperatureSeries(
                timestamps=[
                    deployment,
                    deployment + timedelta(hours=2),
                ],
                temperature_c=[0.0, 10.0],
            )
        ),
        battery=albatross.Battery(
            capacity_ah=10.0,
            nominal_voltage_v=12.0,
            temperature_derating={0.0: 0.5, 10.0: 1.0},
        ),
        storage=albatross.Storage(capacity_mb=1000.0),
        payloads=[],
    )

    timeline = albatross.simulate(scenario).to_pandas()

    assert list(timeline["temperature_c"]) == pytest.approx([0.0, 5.0])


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
        platform=albatross.FixedMooring(temperature=albatross.ConstantTemperature(4.0)),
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
    assert summary["storage_exhaustion"] == (datetime(2026, 1, 2, 11, tzinfo=timezone.utc))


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


def documented_yaml_scenarios(tmp_path: Path) -> list[albatross.Scenario]:
    documentation = Path(__file__).resolve().parents[1] / "doc" / "scenarios.md"
    text = documentation.read_text(encoding="utf-8")
    yaml_examples = re.findall(r"```yaml\s*\n(.*?)\n```", text, flags=re.DOTALL)
    if len(yaml_examples) != 2:
        raise AssertionError(f"expected 2 documented scenario examples, found {len(yaml_examples)}")

    scenarios = []
    for index, yaml_text in enumerate(yaml_examples):
        path = tmp_path / f"documented-scenario-{index}.yaml"
        path.write_text(yaml_text, encoding="utf-8")
        scenarios.append(albatross.load_scenario(path))
    return scenarios


def make_documented_ctd_scenario() -> albatross.Scenario:
    return albatross.Scenario(
        name="ctd-recovery-delay",
        deployment=datetime(2026, 4, 1, tzinfo=timezone.utc),
        scheduled_recovery=datetime(2026, 5, 31, tzinfo=timezone.utc),
        time_step=timedelta(hours=1),
        platform=albatross.FixedMooring(temperature=albatross.ConstantTemperature(8.0)),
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
                    "idle": albatross.PayloadState(
                        current_a=0.020,
                        data_mb_per_sample=0.0,
                    ),
                    "active": albatross.PayloadState(
                        current_a=0.250,
                        data_mb_per_sample=5.0,
                    ),
                },
                schedule=albatross.IntervalSchedule(
                    interval=timedelta(hours=1),
                    startup_duration=timedelta(0),
                    active_duration=timedelta(minutes=2),
                ),
            )
        ],
    )


def test_documented_yaml_scenarios_load_and_match_expected_results(
    tmp_path: Path,
) -> None:
    passive, ctd = documented_yaml_scenarios(tmp_path)
    passive_summary = albatross.simulate(passive).summary()
    ctd_summary = albatross.simulate(ctd).summary()

    assert passive_summary["usable_capacity_wh"] == pytest.approx(960.0)
    assert passive_summary["storage_exhaustion"] == datetime(2026, 1, 2, 11, tzinfo=timezone.utc)
    assert passive_summary["first_limiting_resource"] == "storage"
    assert ctd_summary["usable_capacity_wh"] == pytest.approx(432.0)
    assert ctd_summary["storage_exhaustion"] == datetime(2026, 4, 9, 8, tzinfo=timezone.utc)
    assert ctd_summary["first_limiting_resource"] == "storage"


def test_v02_synthetic_benchmark_fixture() -> None:
    fixture = Path(__file__).resolve().parent / "fixtures" / "v0.2-synthetic-battery-storage.yaml"
    scenario = albatross.load_scenario(fixture)
    summary = albatross.simulate(scenario).summary()

    assert summary["scenario_name"] == "v0.2-synthetic-battery-storage"
    assert summary["usable_capacity_wh"] == pytest.approx(432.0)
    assert summary["storage_exhaustion"] == datetime(2026, 1, 9, 8, tzinfo=timezone.utc)
    assert summary["battery_exhaustion"] is None
    assert summary["first_limiting_resource"] == "storage"


def test_python_and_documented_yaml_ctd_are_reproducible_and_equivalent(
    tmp_path: Path,
) -> None:
    _, yaml_scenario = documented_yaml_scenarios(tmp_path)
    second_yaml_scenario = documented_yaml_scenarios(tmp_path)[1]
    python_scenario = make_documented_ctd_scenario()
    yaml_result = albatross.simulate(yaml_scenario)
    repeated_object_result = albatross.simulate(yaml_scenario)
    reloaded_yaml_result = albatross.simulate(second_yaml_scenario)
    python_result = albatross.simulate(python_scenario)

    assert python_scenario == yaml_scenario
    assert yaml_result.summary() == repeated_object_result.summary()
    assert yaml_result.timeline == repeated_object_result.timeline
    assert yaml_result.to_pandas().equals(repeated_object_result.to_pandas())
    assert yaml_result.to_xarray().identical(repeated_object_result.to_xarray())
    assert yaml_result.summary() == reloaded_yaml_result.summary()
    assert yaml_result.timeline == reloaded_yaml_result.timeline
    assert yaml_result.to_pandas().equals(reloaded_yaml_result.to_pandas())
    assert yaml_result.to_xarray().identical(reloaded_yaml_result.to_xarray())
    assert python_result.summary() == yaml_result.summary()
    assert python_result.timeline == yaml_result.timeline
    assert python_result.to_pandas().equals(yaml_result.to_pandas())
    assert python_result.to_xarray().identical(yaml_result.to_xarray())


def test_public_api_python_examples_compile() -> None:
    documentation = Path(__file__).resolve().parents[1] / "doc" / "public-api.md"
    text = documentation.read_text(encoding="utf-8")
    python_examples = re.findall(r"```python\s*\n(.*?)\n```", text, flags=re.DOTALL)

    assert python_examples
    for example in python_examples:
        compile(example, str(documentation), "exec")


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

    assert json_result["usable_capacity_wh"] == pytest.approx(yaml_result["usable_capacity_wh"])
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
            'deployment: "2026-04-01T00:00:00Z"',
            'deployment: "2026-04-01T00:00:00"',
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


def test_sweep_creates_deterministic_cartesian_product() -> None:
    base = make_scenario()
    first = albatross.sweep(
        base,
        storage__capacity_mb=[1000.0, 1500.0],
        battery__capacity_ah=[40.0, 50.0],
    )
    second = albatross.sweep(
        base,
        battery__capacity_ah=[40.0, 50.0],
        storage__capacity_mb=[1000.0, 1500.0],
    )

    assert len(first) == 4
    assert [result.scenario_name for result in first] == [result.scenario_name for result in second]
    assert first[0].scenario_name == (
        "validation-test[battery.capacity_ah=40.0, storage.capacity_mb=1000.0]"
    )
    assert first[0].summary()["usable_capacity_wh"] == pytest.approx(432.0)
    assert first[2].summary()["usable_capacity_wh"] == pytest.approx(540.0)
    assert "battery.capacity_ah" in first[0].metadata["sweep_parameters"]


def test_sweep_updates_indexed_payload_fields() -> None:
    results = albatross.sweep(
        make_scenario(),
        payloads__0__schedule__active_duration=[
            timedelta(minutes=2),
            timedelta(minutes=5),
        ],
    )

    assert len(results) == 2
    assert (
        results[0].summary()["battery_remaining_wh"] > results[1].summary()["battery_remaining_wh"]
    )
    assert "payloads.0.schedule.active_duration" in results[1].metadata["sweep_parameters"]


def test_sweep_accepts_a_complete_payload_list_override() -> None:
    base = make_scenario()

    results = albatross.sweep(
        base,
        payloads=base.payloads,
        battery__capacity_ah=[40.0, 50.0],
    )

    assert len(results) == 2
    assert all("payloads" in result.metadata["sweep_parameters"] for result in results)


def test_sweep_rejects_unknown_and_empty_parameters() -> None:
    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[SWEEP_PARAMETER_INVALID\]",
    ):
        albatross.sweep(make_scenario(), battery__unknown=[1.0])

    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[SWEEP_PARAMETER_INVALID\]",
    ):
        albatross.sweep(make_scenario(), battery__capacity_ah=[])


def test_sweep_rejects_overlapping_parameter_paths() -> None:
    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[SWEEP_PARAMETER_INVALID\]",
    ):
        albatross.sweep(
            make_scenario(),
            battery=[albatross.Battery(40.0, 12.0, {8.0: 0.9})],
            battery__capacity_ah=[50.0],
        )


def test_summarize_sweep_uses_base_as_nominal_and_margin_extremes() -> None:
    base = _constant_load_scenario(battery_capacity_ah=10.0)
    results = albatross.sweep(base, battery__capacity_ah=[1.0, 2.0, 3.0])

    summary = albatross.summarize_sweep(base, results)

    assert summary["minimum"]["scenario_name"].endswith("battery.capacity_ah=1.0]")
    assert summary["nominal"]["scenario_name"] == "constant-load"
    assert summary["maximum"]["scenario_name"].endswith("battery.capacity_ah=3.0]")
    assert summary["minimum"]["recovery_margin_days"] < summary["maximum"]["recovery_margin_days"]


def test_summarize_sweep_rejects_empty_results() -> None:
    with pytest.raises(
        albatross.ScenarioValidationError,
        match=r"\[SWEEP_RESULTS_INVALID\]",
    ):
        albatross.summarize_sweep(make_scenario(), [])


def test_plot_helpers_report_missing_optional_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    original_import = builtins.__import__

    def import_without_matplotlib(name: str, *args: object, **kwargs: object) -> object:
        if name.startswith("matplotlib"):
            raise ImportError("matplotlib blocked for test")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", import_without_matplotlib)
    with pytest.raises(ImportError, match=r"install 'albatross-marine\[plotting\]'"):
        albatross.plot_battery(albatross.simulate(make_scenario()))


def test_importing_package_does_not_require_matplotlib() -> None:
    import subprocess
    import sys

    code = (
        "import builtins\n"
        "original_import = builtins.__import__\n"
        "def blocked_import(name, *args, **kwargs):\n"
        "    if name.startswith('matplotlib'):\n"
        "        raise ImportError('matplotlib blocked for test')\n"
        "    return original_import(name, *args, **kwargs)\n"
        "builtins.__import__ = blocked_import\n"
        "import albatross\n"
    )
    subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        cwd=Path(__file__).resolve().parents[1],
    )


def test_plot_helpers_render_result_data_and_return_axes() -> None:
    import matplotlib.pyplot as plt

    result = albatross.simulate(_constant_load_scenario(battery_capacity_ah=1.0))
    figure, axes = plt.subplots(1, 3)
    try:
        battery_axes = albatross.plot_battery(result, ax=axes[0])
        storage_axes = albatross.plot_storage(result, ax=axes[1])
        margin_axes = albatross.plot_recovery_margin(result, ax=axes[2])

        assert battery_axes is axes[0]
        assert battery_axes.get_ylabel() == "Battery remaining (Wh)"
        assert list(battery_axes.lines[0].get_ydata()) == pytest.approx(
            [record.battery_remaining_wh for record in result.timeline]
        )
        assert storage_axes is axes[1]
        assert storage_axes.get_ylabel() == "Storage remaining (MB)"
        assert list(storage_axes.lines[0].get_ydata()) == pytest.approx(
            [record.storage_remaining_mb for record in result.timeline]
        )
        assert margin_axes is axes[2]
        assert margin_axes.get_xlabel() == "Recovery margin (days)"
        assert margin_axes.patches[0].get_width() == pytest.approx(result.recovery_margin_days)
        new_axes = albatross.plot_recovery_margin(result)
        assert new_axes.figure is not None
        plt.close(new_axes.figure)
    finally:
        plt.close(figure)
