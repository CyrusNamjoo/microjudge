import json

import numpy as np

from microjudge.eval.cascade import Cascade, load_pair, main, paired_macro_diff


def _synthetic(n=600, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, n)
    src = np.array(["a", "b", "c"])[rng.integers(0, 3, n)]
    # stage 1: noisy; stage 2: accurate
    p1 = np.clip(0.5 + (y - 0.5) * 0.4 + rng.normal(0, 0.25, n), 0.01, 0.99)
    p2 = np.clip(0.5 + (y - 0.5) * 0.8 + rng.normal(0, 0.1, n), 0.01, 0.99)
    return y, p1, p2, src


def test_cascade_respects_cap_and_helps():
    y, p1, p2, src = _synthetic()
    c = Cascade(max_stage2=0.3).fit(y, p1, p2, src)
    pred, esc = c.predict(p1, p2)
    s1, _ = c.stage_preds(p1, p2)
    assert esc.mean() <= 0.3 + 1e-9
    assert (pred == y).mean() > (s1 == y).mean()


def test_zero_cap_means_stage1_only():
    y, p1, p2, src = _synthetic()
    c = Cascade(max_stage2=0.0).fit(y, p1, p2, src)
    assert c.m == 0.0
    pred, esc = c.predict(p1, p2)
    s1, _ = c.stage_preds(p1, p2)
    assert not esc.any() and np.array_equal(pred, s1)


def test_paired_macro_diff_zero_for_identical():
    y, p1, _, src = _synthetic()
    pred = (p1 >= 0.5).astype(int)
    d = paired_macro_diff(y, pred, pred, src, n_boot=100)
    assert d["diff"] == 0 and d["lo"] == 0 and d["hi"] == 0


def _write_run(d, ids, y, p, src):
    d.mkdir(parents=True)
    with open(d / "predictions.jsonl", "w") as f:
        for i, yy, pp, s in zip(ids, y, p, src):
            f.write(json.dumps({"id": i, "source": s, "label": "x", "binary_label": int(yy), "p_supported": float(pp)}) + "\n")


def test_cli_end_to_end(tmp_path, capsys):
    y, p1, p2, src = _synthetic()
    ids = [f"e{i}" for i in range(len(y))]
    for name in ("d1", "d2", "t1", "t2"):
        pass
    _write_run(tmp_path / "d1", ids, y, p1, src)
    _write_run(tmp_path / "d2", ids, y, p2, src)
    y2, q1, q2, s2 = _synthetic(seed=1)
    _write_run(tmp_path / "t1", ids, y2, q1, s2)
    _write_run(tmp_path / "t2", ids[::-1], y2[::-1], q2[::-1], s2[::-1])  # different order: alignment by id
    yy, a, b, _ = load_pair(tmp_path / "t1", tmp_path / "t2")
    assert len(yy) == len(y2)
    assert main(["--dev", str(tmp_path / "d1"), str(tmp_path / "d2"),
                 "--test", "synthetic", str(tmp_path / "t1"), str(tmp_path / "t2"),
                 "--out", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert "ship rule" in out
    assert list((tmp_path / "out").glob("*/cascade.json"))
