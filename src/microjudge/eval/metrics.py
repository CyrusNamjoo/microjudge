"""Evaluation metrics for binary grounded verification.

Conventions
-----------
* ``y`` is an int array, 1 = supported (grounded), 0 = not supported.
* ``p`` is P(supported) in [0, 1].
* Thresholds and calibration parameters are fitted on a dev split only and then
  applied, unchanged, to the test split (see DECISIONS.md, ADR-007).

Balanced accuracy is the headline binary metric because it is what the
LLM-AggreFact leaderboard reports, so our numbers stay comparable.
"""

from __future__ import annotations

from typing import Callable

import numpy as np

MetricFn = Callable[[np.ndarray, np.ndarray], float]


def _validate(y: np.ndarray, p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    y = np.asarray(y).astype(int).reshape(-1)
    p = np.asarray(p, dtype=float).reshape(-1)
    if y.shape != p.shape:
        raise ValueError(f"y and p shapes differ: {y.shape} vs {p.shape}")
    if y.size == 0:
        raise ValueError("empty input")
    if not set(np.unique(y)).issubset({0, 1}):
        raise ValueError("y must be binary 0/1")
    if np.isnan(p).any() or (p < 0).any() or (p > 1).any():
        raise ValueError("p must be probabilities in [0, 1]")
    return y, p


def balanced_accuracy(y, p, threshold: float = 0.5) -> float:
    y, p = _validate(y, p)
    pred = (p >= threshold).astype(int)
    recalls = []
    for cls in (0, 1):
        mask = y == cls
        if mask.any():
            recalls.append(float((pred[mask] == cls).mean()))
    return float(np.mean(recalls))


def precision_recall_f1(y, p, threshold: float = 0.5, positive: int = 1) -> dict[str, float]:
    """P/R/F1 for one class. ``positive=0`` measures detection of unsupported claims."""
    y, p = _validate(y, p)
    pred = (p >= threshold).astype(int)
    tp = int(((pred == positive) & (y == positive)).sum())
    fp = int(((pred == positive) & (y != positive)).sum())
    fn = int(((pred != positive) & (y == positive)).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": prec, "recall": rec, "f1": f1, "support": int((y == positive).sum())}


def brier(y, p) -> float:
    y, p = _validate(y, p)
    return float(np.mean((p - y) ** 2))


def expected_calibration_error(y, p, n_bins: int = 10) -> float:
    """ECE over equal-width bins of P(supported)."""
    y, p = _validate(y, p)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.clip(np.digitize(p, bins[1:-1], right=True), 0, n_bins - 1)
    ece = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.any():
            ece += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(ece)


def risk_coverage(y, p, threshold: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    """Selective prediction curve.

    Confidence = distance of p from the threshold. Examples are answered in
    order of decreasing confidence; at each coverage level we report the error
    rate (risk) among answered examples. Abstained examples would be escalated.
    """
    y, p = _validate(y, p)
    pred = (p >= threshold).astype(int)
    conf = np.abs(p - threshold)
    order = np.argsort(-conf, kind="stable")
    errors = (pred[order] != y[order]).astype(float)
    n = len(y)
    coverage = np.arange(1, n + 1) / n
    risk = np.cumsum(errors) / np.arange(1, n + 1)
    return coverage, risk


def aurc(y, p, threshold: float = 0.5) -> float:
    """Area under the risk-coverage curve (lower is better)."""
    _, risk = risk_coverage(y, p, threshold)
    return float(risk.mean())


def risk_at_coverage(y, p, coverage: float, threshold: float = 0.5) -> float:
    if not 0 < coverage <= 1:
        raise ValueError("coverage must be in (0, 1]")
    cov, risk = risk_coverage(y, p, threshold)
    k = int(np.ceil(coverage * len(cov))) - 1
    return float(risk[max(k, 0)])


def tune_threshold(y, p, grid: np.ndarray | None = None) -> float:
    """Threshold maximising balanced accuracy. Call on DEV data only."""
    y, p = _validate(y, p)
    grid = np.linspace(0.01, 0.99, 99) if grid is None else grid
    scores = [balanced_accuracy(y, p, t) for t in grid]
    return float(grid[int(np.argmax(scores))])


# --------------------------------------------------------------------------- #
# Uncertainty: bootstrap confidence intervals
# --------------------------------------------------------------------------- #


def bootstrap_ci(
    metric: MetricFn, y, p, n_boot: int = 1000, alpha: float = 0.05, seed: int = 0
) -> dict[str, float]:
    y, p = _validate(y, p)
    rng = np.random.default_rng(seed)
    n = len(y)
    point = metric(y, p)
    stats = []
    for _ in range(n_boot):
        i = rng.integers(0, n, n)
        if len(np.unique(y[i])) < 2:  # balanced accuracy needs both classes
            continue
        stats.append(metric(y[i], p[i]))
    lo, hi = np.quantile(stats, [alpha / 2, 1 - alpha / 2])
    return {"point": float(point), "lo": float(lo), "hi": float(hi), "n": n}


def paired_bootstrap_diff(
    metric: MetricFn, y, p_a, p_b, n_boot: int = 1000, alpha: float = 0.05, seed: int = 0
) -> dict[str, float]:
    """CI for metric(A) - metric(B) on the SAME examples.

    This, not overlapping per-system CIs, is the test used for go/no-go
    decisions: if the interval excludes 0, the difference is unlikely to be
    resampling noise.
    """
    y, p_a = _validate(y, p_a)
    _, p_b = _validate(y, p_b)
    rng = np.random.default_rng(seed)
    n = len(y)
    point = metric(y, p_a) - metric(y, p_b)
    diffs = []
    for _ in range(n_boot):
        i = rng.integers(0, n, n)
        if len(np.unique(y[i])) < 2:
            continue
        diffs.append(metric(y[i], p_a[i]) - metric(y[i], p_b[i]))
    lo, hi = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])
    return {"diff": float(point), "lo": float(lo), "hi": float(hi), "n": n}


def summarize(y, p, threshold: float = 0.5, n_boot: int = 1000, seed: int = 0) -> dict:
    """All headline metrics for one system on one evaluation set."""
    y, p = _validate(y, p)
    bacc = lambda yy, pp: balanced_accuracy(yy, pp, threshold)  # noqa: E731
    return {
        "n": int(len(y)),
        "positive_rate": float(y.mean()),
        "threshold": threshold,
        "balanced_accuracy": bootstrap_ci(bacc, y, p, n_boot=n_boot, seed=seed),
        "unsupported_detection": precision_recall_f1(y, p, threshold, positive=0),
        "supported": precision_recall_f1(y, p, threshold, positive=1),
        "brier": brier(y, p),
        "ece": expected_calibration_error(y, p),
        "aurc": aurc(y, p, threshold),
    }


def auroc(y, s) -> float:
    """Area under the ROC curve via the rank-sum (Mann-Whitney) formula; ties count 0.5."""
    y = np.asarray(y).astype(int).reshape(-1)
    s = np.asarray(s, dtype=float).reshape(-1)
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        raise ValueError("AUROC needs both classes")
    greater = (pos[:, None] > neg[None, :]).sum()
    ties = (pos[:, None] == neg[None, :]).sum()
    return float((greater + 0.5 * ties) / (len(pos) * len(neg)))


def subtype_separation(labels, p, n_boot: int = 1000, seed: int = 0) -> dict[str, float]:
    """Spike gate G2(b): among NOT-supported examples, does P(supported) separate
    contradicted (coded 1) from unsupported (coded 0)?

    AUROC near 0.5 means a binary verifier gives no signal about the subtype.
    The direction is not assumed, so we also report max(AUROC, 1 - AUROC).
    """
    labels = np.asarray([getattr(lab, "value", lab) for lab in labels])
    p = np.asarray(p, dtype=float)
    m = np.isin(labels, ["contradicted", "unsupported"])
    y = (labels[m] == "contradicted").astype(int)
    if len(np.unique(y)) < 2:
        raise ValueError("Need both contradicted and unsupported examples")
    ci = bootstrap_ci(auroc, y, p[m], n_boot=n_boot, seed=seed)
    ci["direction_free"] = max(ci["point"], 1 - ci["point"])
    return ci


def per_group(y, p, groups, threshold: float = 0.5) -> dict[str, float]:
    """Balanced accuracy per group (e.g. per source dataset), plus macro mean.

    LLM-AggreFact reports the macro average over its component datasets.
    """
    y, p = _validate(y, p)
    groups = np.asarray(groups)
    out = {}
    for g in sorted(set(groups.tolist())):
        m = groups == g
        if len(np.unique(y[m])) == 2:
            out[str(g)] = balanced_accuracy(y[m], p[m], threshold)
    out["_macro"] = float(np.mean(list(out.values()))) if out else float("nan")
    return out


def macro_bootstrap_ci(
    y, p, groups, threshold: float = 0.5, n_boot: int = 1000, alpha: float = 0.05, seed: int = 0
) -> dict[str, float]:
    """CI for the macro (per-group mean) balanced accuracy, the LLM-AggreFact headline.

    Stratified bootstrap: each group is resampled within itself, so every replicate keeps
    the same groups and group sizes. Groups lacking both classes are excluded throughout.
    """
    y, p = _validate(y, p)
    groups = np.asarray(groups)
    idx_by_group = [np.where(groups == g)[0] for g in sorted(set(groups.tolist()))]
    idx_by_group = [ix for ix in idx_by_group if len(np.unique(y[ix])) == 2]
    if not idx_by_group:
        raise ValueError("No group contains both classes")
    rng = np.random.default_rng(seed)

    def macro(sel_groups):
        vals = []
        for ix in sel_groups:
            if len(np.unique(y[ix])) < 2:
                return None
            vals.append(balanced_accuracy(y[ix], p[ix], threshold))
        return float(np.mean(vals))

    point = macro(idx_by_group)
    stats = []
    for _ in range(n_boot):
        m = macro([rng.choice(ix, len(ix)) for ix in idx_by_group])
        if m is not None:
            stats.append(m)
    lo, hi = np.quantile(stats, [alpha / 2, 1 - alpha / 2])
    return {"point": point, "lo": float(lo), "hi": float(hi), "n_groups": len(idx_by_group)}


TERNARY = ("supported", "unsupported", "contradicted")


def ternary_report(labels, probs, n_boot: int = 1000, seed: int = 0) -> dict:
    """Three-class evaluation for verifiers that output (n, 3) probabilities in TERNARY order.

    Reports accuracy, macro-F1 (with bootstrap CI), per-class precision/recall/F1 and the
    confusion matrix (rows = gold, columns = predicted).
    """
    gold = np.asarray([TERNARY.index(getattr(lab, "value", lab)) for lab in labels])
    probs = np.asarray(probs, dtype=float)
    if probs.shape != (len(gold), 3):
        raise ValueError("probs must have shape (n, 3)")
    pred = probs.argmax(1)

    def macro_f1(g, pr):
        f1s = []
        for c in range(3):
            tp = np.sum((pr == c) & (g == c))
            fp = np.sum((pr == c) & (g != c))
            fn = np.sum((pr != c) & (g == c))
            f1s.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
        return float(np.mean(f1s))

    rng = np.random.default_rng(seed)
    boots = [macro_f1(gold[i], pred[i]) for i in (rng.integers(0, len(gold), len(gold)) for _ in range(n_boot))]
    conf = np.zeros((3, 3), dtype=int)
    for g, pr in zip(gold, pred):
        conf[g, pr] += 1
    per_class = {}
    for c, name in enumerate(TERNARY):
        tp, fp, fn = conf[c, c], conf[:, c].sum() - conf[c, c], conf[c, :].sum() - conf[c, c]
        prec = float(tp / (tp + fp)) if tp + fp else 0.0
        rec = float(tp / (tp + fn)) if tp + fn else 0.0
        per_class[name] = {"precision": prec, "recall": rec, "f1": 0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec), "support": int(conf[c].sum())}
    return {
        "accuracy": float(np.mean(gold == pred)),
        "macro_f1": {"point": macro_f1(gold, pred), "lo": float(np.percentile(boots, 2.5)), "hi": float(np.percentile(boots, 97.5))},
        "per_class": per_class,
        "confusion": {"rows_gold_cols_pred": list(TERNARY), "matrix": conf.tolist()},
    }
