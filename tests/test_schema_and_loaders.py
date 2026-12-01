from pathlib import Path

import pytest

from microjudge.data.loaders import aggrefact_row_to_example, load_ragtruth, ragtruth_label
from microjudge.schema import Example, Label, load_examples, save_examples

FIX = Path(__file__).parent / "fixtures"


def test_example_roundtrip(tmp_path):
    e = Example(id="x1", document="Staff get 20 days of leave.", claim="Staff get 25 days.", label="contradicted",
                question="How much leave?", domain="hr-policy")
    assert e.label is Label.CONTRADICTED and e.binary_label == 0
    path = tmp_path / "ex.jsonl"
    save_examples(path, [e])
    assert load_examples(path) == [e]


def test_example_validation():
    with pytest.raises(ValueError):
        Example(id="x", document="  ", claim="c", label=Label.SUPPORTED)
    with pytest.raises(ValueError):
        Example.from_dict({"id": "x", "document": "d", "claim": "c", "label": "supported", "typo_field": 1})


def test_duplicate_ids_rejected(tmp_path):
    e = Example(id="dup", document="d", claim="c", label=Label.SUPPORTED)
    save_examples(tmp_path / "d.jsonl", [e, e])
    with pytest.raises(ValueError, match="duplicate"):
        load_examples(tmp_path / "d.jsonl")


def test_domain_schema_example_file_is_valid():
    examples = load_examples(Path(__file__).parents[1] / "data" / "domain" / "schema_example.jsonl")
    assert {e.label for e in examples} == {Label.SUPPORTED, Label.UNSUPPORTED, Label.CONTRADICTED}


def test_aggrefact_mapping():
    e = aggrefact_row_to_example({"dataset": "ExpertQA", "doc": "d", "claim": "c", "label": 0}, 3, "test")
    assert e.label is Label.NOT_SUPPORTED and e.source == "llm-aggrefact/ExpertQA" and e.id == "aggrefact-test-3"
    with pytest.raises(KeyError):
        aggrefact_row_to_example({"doc": "d"}, 0, "test")


def test_ragtruth_label_rules():
    assert ragtruth_label([]) is Label.SUPPORTED
    assert ragtruth_label([{"label_type": "Evident Baseless Info"}]) is Label.UNSUPPORTED
    assert ragtruth_label([{"label_type": "Subtle Baseless Info"}, {"label_type": "Evident Conflict"}]) is Label.CONTRADICTED
    with pytest.raises(ValueError):
        ragtruth_label([{"label_type": "Something New"}])


def test_load_ragtruth_fixture():
    ex = load_ragtruth(FIX / "ragtruth_response.jsonl", FIX / "ragtruth_source_info.jsonl", split="test")
    by_id = {e.id: e for e in ex}
    assert set(by_id) == {"ragtruth-r1", "ragtruth-r2", "ragtruth-r3"}  # r4 is train split
    assert by_id["ragtruth-r1"].question == "How many days of annual leave?"
    assert by_id["ragtruth-r2"].label is Label.CONTRADICTED
    assert by_id["ragtruth-r3"].label is Label.UNSUPPORTED
    assert by_id["ragtruth-r3"].source == "ragtruth/Summary"


def test_split_by_document_has_no_shared_documents():
    from microjudge.schema import split_by_document

    ex = [Example(id=f"e{i}", document=f"doc {i % 5}", claim="c", label=Label.SUPPORTED) for i in range(20)]
    dev, test = split_by_document(ex, seed=1)
    assert len(dev) + len(test) == 20
    assert not ({e.document for e in dev} & {e.document for e in test})
