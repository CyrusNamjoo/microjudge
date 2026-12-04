import numpy as np
import pytest

from microjudge.eval.metrics import ternary_report
from microjudge.eval.run import evaluate
from microjudge.schema import Example, Label
from microjudge.verifiers.base import Verifier
from microjudge.verifiers.nli import aggregate_chunks, label_order


def test_label_order_maps_model_columns():
    assert label_order({0: "entailment", 1: "neutral", 2: "contradiction"}) == [0, 1, 2]
    assert label_order({"0": "CONTRADICTION", "1": "ENTAILMENT", "2": "NEUTRAL"}) == [1, 2, 0]
    with pytest.raises(ValueError):
        label_order({0: "yes", 1: "no", 2: "maybe"})


def test_aggregate_picks_most_decisive_chunk():
    chunks = np.array([[0.1, 0.8, 0.1], [0.7, 0.2, 0.1], [0.05, 0.1, 0.85]])
    assert np.allclose(aggregate_chunks(chunks), [0.05, 0.1, 0.85])
    assert np.allclose(aggregate_chunks(chunks[:2]), [0.7, 0.2, 0.1])
    assert np.allclose(aggregate_chunks(chunks[:1]), [0.1, 0.8, 0.1])
    with pytest.raises(ValueError):
        aggregate_chunks(np.zeros((0, 3)))


def test_ternary_report_perfect_and_confusion():
    labels = ["supported", "unsupported", "contradicted", "supported"]
    probs = np.eye(3)[[0, 1, 2, 0]]
    r = ternary_report(labels, probs, n_boot=50)
    assert r["accuracy"] == 1.0 and r["macro_f1"]["point"] == 1.0
    assert r["confusion"]["matrix"] == [[2, 0, 0], [0, 1, 0], [0, 0, 1]]


class _TernaryOracle(Verifier):
    name = "tern-oracle"

    def predict_ternary(self, examples):
        idx = {Label.SUPPORTED: 0, Label.UNSUPPORTED: 1, Label.CONTRADICTED: 2}
        return np.array([np.eye(3)[idx[e.label]] * 0.9 + 0.1 / 3 for e in examples])

    def predict_proba(self, examples):
        return self.predict_ternary(examples)[:, 0]


def test_evaluate_writes_ternary_fields(tmp_path):
    labs = [Label.SUPPORTED, Label.UNSUPPORTED, Label.CONTRADICTED] * 10
    ex = [Example(id=f"x{i}", document="d", claim="c", label=l, source=f"s{i % 2}") for i, l in enumerate(labs)]
    res = evaluate(_TernaryOracle(), ex, tmp_path, "run", {})
    m = res["metrics"]
    assert m["ternary"]["accuracy"] == 1.0
    assert m["subtype_separation_auroc_pcontra"]["point"] == 1.0
    first = (tmp_path / "run" / "predictions.jsonl").read_text().splitlines()[0]
    assert "p_contradicted" in first
