"""Offline paired ETA evaluation. Never query live orders or generate observations."""
import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from statistics import mean, median


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Expected ISO-8601 timestamp with timezone")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Invalid timestamp") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("Timezone required")
    return dt


def minutes(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise ValueError("ETA must be a positive number of minutes")
    if not math.isfinite(value) or not 0 < value <= 1440:
        raise ValueError("ETA outside supported 1-day bound")
    return float(value)


def metrics(errors):
    absolute = sorted(abs(e) for e in errors)
    n = len(errors)
    return {
        "mae_minutes": mean(absolute),
        "median_absolute_error_minutes": median(absolute),
        "rmse_minutes": math.sqrt(mean(e * e for e in errors)),
        "mean_signed_error_minutes": mean(errors),
        "p90_absolute_error_minutes": absolute[math.ceil(0.9 * n) - 1],
        "within_5_minutes_fraction": sum(e <= 5 for e in absolute) / n,
        "within_10_minutes_fraction": sum(e <= 10 for e in absolute) / n,
    }


def evaluate(rows):
    ids = set()
    calibration_arrivals = []
    test_predictions = []
    road_errors, straight_errors = [], []
    revisions = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each row must be an object")
        if row.get("source_kind") != "consented_field":
            raise ValueError("Only consented field records; synthetic data is excluded")
        for key in ("scenario_id", "permission_id", "road_source_revision"):
            value = row.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Missing required research metadata: " + key)
        scenario = row["scenario_id"]
        if scenario in ids:
            raise ValueError("Duplicate scenario ID")
        ids.add(scenario)
        predicted = timestamp(row.get("predicted_at"))
        departure = timestamp(row.get("departed_at"))
        arrival = timestamp(row.get("arrived_at"))
        if not predicted <= departure < arrival:
            raise ValueError("Prediction must precede departure and observed arrival")
        actual = minutes((arrival - departure).total_seconds() / 60)
        road = minutes(row.get("road_eta_minutes"))
        straight = minutes(row.get("straight_eta_minutes"))
        if row.get("split") == "calibration":
            calibration_arrivals.append(arrival)
        elif row.get("split") == "test":
            test_predictions.append(predicted)
            revisions.add(row["road_source_revision"])
            road_errors.append(road - actual)
            straight_errors.append(straight - actual)
        else:
            raise ValueError("Split must be calibration or test")
    if not road_errors:
        raise ValueError("No held-out field observations")
    if calibration_arrivals and max(calibration_arrivals) > min(test_predictions):
        raise ValueError("Calibration observations overlap test prediction time")
    return {
        "scope": "Paired held-out consented delivery travel duration; not live traffic or guaranteed ETA.",
        "test_count": len(road_errors),
        "calibration_count": len(calibration_arrivals),
        "road_source_revisions": sorted(revisions),
        "road": metrics(road_errors),
        "straight_line": metrics(straight_errors),
        "road_mae_improvement_minutes": metrics(straight_errors)["mae_minutes"] - metrics(road_errors)["mae_minutes"],
        "limitations": [
            "Permission identifiers and prediction timestamps require independent operator verification.",
            "Predictions must use the same departure, destination and service-time convention.",
            "Sample is not necessarily representative; no causal or live-traffic claim.",
        ] + (["Fewer than 30 test observations; exploratory results only."] if len(road_errors) < 30 else []),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    if args.manifest.resolve() == args.output.resolve():
        p.error("Output must not overwrite the manifest")
    raw = args.manifest.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    report = evaluate(rows)
    report["manifest_sha256"] = hashlib.sha256(raw).hexdigest()
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("Wrote aggregate held-out ETA report")


if __name__ == "__main__":
    main()
