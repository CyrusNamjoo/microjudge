"""Post-hoc calibration of P(supported).

Temperature scaling on the logit of an existing probability: one parameter,
cannot change the ranking of examples (so it cannot change AUROC/AURC), only
how confident the scores are. Fit on dev, apply to test.
"""

from __future__ import annotations

import numpy as np

_EPS = 1e-6


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), _EPS, 1 - _EPS)
    return np.log(p / (1 - p))


def _nll(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p, _EPS, 1 - _EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


class TemperatureScaler:
    def __init__(self) -> None:
        self.temperature: float | None = None

    def fit(self, y, p, grid: np.ndarray | None = None) -> "TemperatureScaler":
        y = np.asarray(y).astype(int)
        z = _logit(p)
        grid = np.exp(np.linspace(np.log(0.05), np.log(20.0), 400)) if grid is None else grid
        losses = [_nll(y, 1 / (1 + np.exp(-z / t))) for t in grid]
        self.temperature = float(grid[int(np.argmin(losses))])
        return self

    def transform(self, p) -> np.ndarray:
        if self.temperature is None:
            raise RuntimeError("TemperatureScaler is not fitted")
        return 1 / (1 + np.exp(-_logit(p) / self.temperature))

    def to_dict(self) -> dict:
        return {"method": "temperature", "temperature": self.temperature}
