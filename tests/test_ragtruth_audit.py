import csv
from pathlib import Path

from microjudge.data.ragtruth_audit import sample, score

FIX = Path(__file__).parent / "fixtures"
R, S = FIX / "ragtruth_response.jsonl", FIX / "ragtruth_source_info.jsonl"


def test_sample_is_blind_and_stratified(tmp_path):
    k = sample(R, S, n=3, out_dir=tmp_path)
    assert k == 3  # one per label in the fixture's test split
    md = (tmp_path / "ragtruth_audit.md").read_text(encoding="utf-8")
    body = md.split("## 1.", 1)[1]  # everything after the instructions
    assert "Conflict" not in body and "Baseless" not in body
    for lab in ("supported", "unsupported", "contradicted"):
        assert lab not in body.lower()
    rows = list(csv.DictReader((tmp_path / "ragtruth_audit_labels.csv").open(encoding="utf-8-sig")))
    assert {r["your_label"] for r in rows} == {""}


def test_score_agreement(tmp_path):
    sample(R, S, n=3, out_dir=tmp_path)
    path = tmp_path / "ragtruth_audit_labels.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    truth = {"ragtruth-r1": "supported", "ragtruth-r2": "contradicted", "ragtruth-r3": "supported"}  # one disagreement
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["item", "id", "your_label", "notes"])
        w.writeheader()
        for r in rows:
            r["your_label"] = truth[r["id"]]
            w.writerow(r)
    res = score(R, S, path)
    assert res["n"] == 3 and abs(res["agreement"] - 2 / 3) < 1e-9
    assert res["confusion"][("unsupported", "supported")] == 1
