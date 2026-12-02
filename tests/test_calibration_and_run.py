import json

import numpy as np
import pytest

from microjudge.calibration import TemperatureScaler, _nll
from microjudge.eval.compare import compare
from microjudge.eval.run import evaluate
from microjudge.schema import Example, Label
from microjudge.verifiers import available, get_verifier
from microjudge.verifiers.base import Verifier
from microjudge.verifiers.lettucedetect import spans_to_support_prob


def test_temperature_scaling_fixes_overconfidence():
    rng = np.random.default_rng(0)
    true_p = rng.uniform(0.1, 0.9, 5000)
    y = (rng.random(5000) < true_p).astype(int)  # labels drawn from calibrated probabilities
    z = np.log(true_p / (1 - true_p)) * 4  # overconfident by factor 4
    p_over = 1 / (1 + np.exp(-z))
    ts = TemperatureScaler().fit(y, p_over)
    assert 3.0 < ts.temperature < 5.0
    assert _nll(y, ts.transform(p_over)) < _nll(y, p_over)
    # monotone: ranking unchanged
    assert np.array_equal(np.argsort(p_over, kind="stable"), np.argsort(ts.transform(p_over), kind="stable"))


def test_lettuce_span_aggregation():
    assert spans_to_support_prob([]) == 1.0
    assert spans_to_support_prob([{"confidence": 0.2}, {"confidence": 0.9}]) == pytest.approx(0.1)


class _Oracle(Verifier):
    name = "oracle"

    def predict_proba(self, examples):
        return np.array([0.95 if e.label is Label.SUPPORTED else 0.05 for e in examples])


def _examples(n=40):
    labels = [Label.SUPPORTED, Label.CONTRADICTED, Label.UNSUPPORTED, Label.NOT_SUPPORTED]
    return [Example(id=f"e{i}", document=f"doc {i}", claim=f"claim {i}", label=labels[i % 4],
                    source="a" if i % 2 else "b") for i in range(n)]


def test_evaluate_and_compare_end_to_end(tmp_path):
    ex = _examples()
    r1 = evaluate(_Oracle(), ex, tmp_path, "oracle", {"test": True})
    r2 = evaluate(get_verifier("constant-supported"), ex, tmp_path, "const", {"test": True})
    assert r1["metrics"]["balanced_accuracy"]["point"] == 1.0
    assert r2["metrics"]["balanced_accuracy"]["point"] == 0.5
    run = json.loads((tmp_path / "oracle" / "run.json").read_text())
    assert run["n_examples"] == 40 and "seconds_per_example" in run
    table = compare([tmp_path / "const", tmp_path / "oracle"], ref=tmp_path / "const")
    assert "| oracle | 40 |" in table and "+0.500" in table


def test_registry_lists_baselines():
    names = available()
    for n in ["minicheck-flan-t5-large", "hhem-2.1-open", "lettucedetect-base", "constant-supported"]:
        assert n in names


def test_sample_per_source_covers_every_source():
    from microjudge.eval.run import sample_per_source

    ex = _examples(40)  # sources "a" and "b", 20 each
    s = sample_per_source(ex, 5, seed=1)
    assert len(s) == 10
    assert {e.source for e in s} == {"a", "b"}
    assert sample_per_source(ex, 5, seed=1) == s  # deterministic
    assert len(sample_per_source(ex, 100)) == 40  # caps at group size


def test_rescore_reproduces_metrics(tmp_path):
    from microjudge.eval.rescore import rescore

    ex = _examples()
    r = evaluate(_Oracle(), ex, tmp_path, "o", {})
    m = rescore(tmp_path / "o")
    assert m["balanced_accuracy"]["point"] == r["metrics"]["balanced_accuracy"]["point"]
    assert m["macro_balanced_accuracy"]["point"] == 1.0
    assert (tmp_path / "o" / "metrics_rescored.json").exists()


def test_hhem_chunk_words():
    from microjudge.verifiers.hhem import chunk_words

    assert chunk_words("a b c", size=10, overlap=2) == ["a b c"]
    text = " ".join(str(i) for i in range(1000))
    chunks = chunk_words(text, size=400, overlap=50)
    assert all(len(c.split()) <= 400 for c in chunks)
    assert chunks[0].split()[-50:] == chunks[1].split()[:50]  # overlap kept
    covered = set(w for c in chunks for w in c.split())
    assert covered == set(text.split())  # nothing dropped


class _Noisy(Verifier):
    """Overconfident, threshold-shifted verifier: informative but miscalibrated."""

    name = "noisy"

    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)

    def predict_proba(self, examples):
        y = np.array([e.binary_label for e in examples])
        z = (y - 0.3) * 2.0 + self.rng.normal(0, 1.2, len(y))
        return 1 / (1 + np.exp(-4 * z))


def _big(n, seed):
    rng = np.random.default_rng(seed)
    return [Example(id=f"x{seed}-{i}", document="d", claim="c",
                    label=Label.SUPPORTED if rng.random() < 0.6 else Label.NOT_SUPPORTED,
                    source=f"s{i % 3}") for i in range(n)]


def test_calibrate_dev_to_test(tmp_path):
    from microjudge.eval.calibrate import calibrate

    evaluate(_Noisy(1), _big(800, 1), tmp_path, "dev", {"split": "dev"})
    evaluate(_Noisy(2), _big(800, 2), tmp_path, "test", {"split": "test"})
    r = calibrate(tmp_path / "dev", tmp_path / "test", coverage=0.8)
    t = r["test"]
    assert r["fitted_on_dev"]["temperature"] > 1.5  # detects overconfidence
    assert t["ece_after"] < t["ece_before"]
    sel = t["selective"]
    assert 0.7 < sel["test_coverage"] < 0.9
    assert sel["risk_answered"] < sel["risk_full_coverage"]
    assert sel["risk_reduction"]["lo"] > 0
    assert (tmp_path / "test" / "calibration.json").exists()


def test_calibrate_refuses_same_split(tmp_path):
    from microjudge.eval.calibrate import calibrate

    evaluate(_Noisy(1), _big(200, 1), tmp_path, "a", {"split": "test"})
    evaluate(_Noisy(2), _big(200, 2), tmp_path, "b", {"split": "test"})
    with pytest.raises(ValueError, match="same split"):
        calibrate(tmp_path / "a", tmp_path / "b")
