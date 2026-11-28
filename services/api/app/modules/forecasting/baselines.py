"""Deterministic demand baselines; inputs are chronological daily demand.

Observed stockout sales are censored and must be supplied as missing values,
not zeros. These simple baselines do not correct censored demand statistically.
"""
from math import isfinite
from typing import Sequence


def _validate(values: Sequence[float | None], horizon: int) -> list[float | None]:
    if not 1 <= horizon <= 365:
        raise ValueError("horizon must be between 1 and 365 days")
    if not values:
        raise ValueError("at least one observation is required")
    if any(v is not None and (not isfinite(v) or v < 0) for v in values):
        raise ValueError("observations must be finite and nonnegative")
    return list(values)


def moving_average(values: Sequence[float | None], horizon: int, window: int = 7) -> list[float]:
    data = _validate(values, horizon)
    if window < 1:
        raise ValueError("window must be positive")
    observed = [v for v in data[-window:] if v is not None]
    if not observed:
        raise ValueError("no observed demand in the window")
    return [sum(observed) / len(observed)] * horizon


def seasonal_naive(values: Sequence[float | None], horizon: int, period: int = 7) -> list[float]:
    data = _validate(values, horizon)
    if period < 1 or len(data) < period:
        raise ValueError("at least one complete seasonal period is required")
    season = data[-period:]
    if any(v is None for v in season):
        raise ValueError("last seasonal period contains missing observations")
    return [float(season[i % period]) for i in range(horizon)]


def tsb(values: Sequence[float | None], horizon: int, alpha: float = 0.2, beta: float = 0.2) -> list[float]:
    data = _validate(values, horizon)
    if not (0 < alpha <= 1 and 0 < beta <= 1):
        raise ValueError("alpha and beta must be in (0, 1]")
    observed = [v for v in data if v is not None]
    if not observed:
        raise ValueError("at least one observed demand value is required")
    positive = next((v for v in observed if v > 0), None)
    if positive is None:
        return [0.0] * horizon
    size, probability = positive, 0.0
    for value in observed:
        occurred = value > 0
        probability += beta * (int(occurred) - probability)
        if occurred:
            size += alpha * (value - size)
    return [size * probability] * horizon
