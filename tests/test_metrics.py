import numpy as np
import pytest

from microjudge.eval import metrics as M


def test_balanced_accuracy_perfect_and_constant():
    y = np.array([1, 1, 1, 0])
    assert M.balanced_accuracy(y, np.array([0.9, 0.8, 0.7, 0.1])) == 1.0
    # predicting "supported" for everything scores 0.5, not 0.75 (class imbalance)
    assert M.balanced_accuracy(y, np.ones(4)) == 0.5


def test_unsupported_detection_prf():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.2, 0.9, 0.8, 0.1])  # one hit, one miss, one false alarm
    r = M.precision_recall_f1(y, p, positive=0)
    assert r["precision"] == pytest.approx(0.5)
    assert r["recall"] == pytest.approx(0.5)
    assert r["support"] == 2


def test_ece_zero_when_calibrated_bins():
    y = np.array([1, 0] * 50)
    p = np.full(100, 0.5)
    assert M.expected_calibration_error(y, p) == pytest.approx(0.0)


def test_risk_coverage_orders_by_confidence():
    y = np.array([1, 0, 1, 0])
    p = np.array([0.99, 0.01, 0.6, 0.55])  # last one is a low-confidence error
    cov, risk = M.risk_coverage(y, p)
    assert cov[-1] == 1.0
    assert risk[0] == 0.0  # most confident answer is correct
    assert risk[-1] == pytest.approx(0.25)
    assert M.risk_at_coverage(y, p, 0.75) == 0.0


def test_tune_threshold_finds_separating_point():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.3, 0.7, 0.9])
    t = M.tune_threshold(y, p)
    assert 0.3 < t <= 0.7


def test_bootstrap_ci_contains_point():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 300)
    p = np.clip(y * 0.6 + rng.random(300) * 0.4, 0, 1)
    ci = M.bootstrap_ci(M.balanced_accuracy, y, p, n_boot=200)
    assert ci["lo"] <= ci["point"] <= ci["hi"]


def test_paired_diff_detects_clear_improvement():
    rng = np.random.default_rng(2)
    y = rng.integers(0, 2, 400)
    good = np.where(y == 1, 0.8, 0.2)
    noisy = rng.random(400)
    d = M.paired_bootstrap_diff(M.balanced_accuracy, y, good, noisy, n_boot=300)
    assert d["lo"] > 0


def test_paired_diff_identical_systems_is_zero():
    y = np.array([0, 1] * 20)
    p = np.linspace(0, 1, 40)
    d = M.paired_bootstrap_diff(M.balanced_accuracy, y, p, p, n_boot=100)
    assert d["diff"] == 0 and d["lo"] == 0 and d["hi"] == 0


def test_per_group_macro():
    y = np.array([1, 0, 1, 0])
    p = np.array([0.9, 0.1, 0.1, 0.9])
    g = ["a", "a", "b", "b"]
    r = M.per_group(y, p, g)
    assert r["a"] == 1.0 and r["b"] == 0.0 and r["_macro"] == 0.5


@pytest.mark.parametrize("bad", [np.array([0.5, 1.5]), np.array([np.nan, 0.5])])
def test_rejects_invalid_probabilities(bad):
    with pytest.raises(ValueError):
        M.balanced_accuracy(np.array([0, 1]), bad)


def test_rejects_non_binary_labels():
    with pytest.raises(ValueError):
        M.balanced_accuracy(np.array([0, 2]), np.array([0.1, 0.9]))


def test_auroc_known_values():
    assert M.auroc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]) == 1.0
    assert M.auroc([0, 1], [0.5, 0.5]) == 0.5


def test_subtype_separation_no_signal():
    labels = ["contradicted", "unsupported"] * 30 + ["supported"] * 10
    p = [0.2] * 60 + [0.9] * 10  # same score for both subtypes
    r = M.subtype_separation(labels, p, n_boot=100)
    assert r["point"] == 0.5 and r["lo"] <= 0.5 <= r["hi"]


def test_macro_bootstrap_ci_matches_per_group_mean():
    rng = np.random.default_rng(3)
    y = rng.integers(0, 2, 600)
    p = np.clip(y * 0.5 + rng.random(600) * 0.5, 0, 1)
    g = np.repeat(["a", "b", "c"], 200)
    ci = M.macro_bootstrap_ci(y, p, g, n_boot=200)
    assert ci["point"] == pytest.approx(M.per_group(y, p, g)["_macro"])
    assert ci["lo"] <= ci["point"] <= ci["hi"] and ci["n_groups"] == 3
