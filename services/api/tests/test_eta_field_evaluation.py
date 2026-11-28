from copy import deepcopy
import pytest
from app.modules.delivery.evaluate_eta import evaluate


def row(**updates):
    return dict(scenario_id="research-1", permission_id="fixture-permission",
                source_kind="consented_field", split="test", road_source_revision="fixture",
                predicted_at="2026-01-02T10:00:00+05:30",
                departed_at="2026-01-02T10:05:00+05:30",
                arrived_at="2026-01-02T10:25:00+05:30",
                road_eta_minutes=22, straight_eta_minutes=12, **{}) | updates


def test_paired_eta_metrics_on_test_fixtures_only():
    report = evaluate([row(), row(scenario_id="research-2", road_eta_minutes=16, straight_eta_minutes=18)])
    assert report["test_count"] == 2
    assert report["road"]["mae_minutes"] == 3
    assert report["road"]["mean_signed_error_minutes"] == -1
    assert report["straight_line"]["mae_minutes"] == 5
    assert report["road_mae_improvement_minutes"] == 2
    assert report["road"]["p90_absolute_error_minutes"] == 4
    assert report["road"]["within_5_minutes_fraction"] == 1
    assert "exploratory" in report["limitations"][-1]


@pytest.mark.parametrize("change", [
    {"source_kind": "synthetic_fixture"},
    {"permission_id": ""},
    {"predicted_at": "2026-01-02T10:10:00+05:30"},
    {"departed_at": "2026-01-02T10:05:00"},
    {"arrived_at": "2026-01-02T10:04:00+05:30"},
    {"road_eta_minutes": float("nan")},
    {"road_eta_minutes": True},
    {"straight_eta_minutes": 0},
    {"split": "train"},
])
def test_reject_invalid_observations(change):
    with pytest.raises(ValueError):
        evaluate([row(**change)])


def test_reject_duplicate_and_empty_or_calibration_only():
    for rows in ([], [row(), deepcopy(row())], [row(split="calibration")]):
        with pytest.raises(ValueError):
            evaluate(rows)


def test_calibration_must_precede_all_test_predictions():
    calibration = row(scenario_id="cal", split="calibration")
    with pytest.raises(ValueError):
        evaluate([calibration, row()])
    earlier = calibration | {"predicted_at":"2026-01-01T10:00:00+05:30",
                             "departed_at":"2026-01-01T10:05:00+05:30",
                             "arrived_at":"2026-01-01T10:25:00+05:30"}
    assert evaluate([earlier, row()])["test_count"] == 1
