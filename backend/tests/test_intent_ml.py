"""The trained objective model and how it plugs into the rule-based classifier."""

import pytest

from backend.intent_engine.ml import model as M
from backend.intent_engine.ml.dataset import OBJECTIVES, generate


def objectives(a):
    return {o.objective: o for o in a.classification.objectives}


@pytest.mark.parametrize("text,objective,category", [
    ("Spread web traffic from R2 to R7 over several paths", "LOAD_BALANCE", "AVOID_CONGESTION"),
    ("R3 -> R7 traffic should dodge busy links", "AVOID_CONGESTION", "AVOID_CONGESTION"),
    ("From R1 to R7 keep the round trip short", "MINIMIZE_LATENCY", "LOW_LATENCY"),
])
def test_model_finds_paraphrases_the_rules_miss(parser, monkeypatch, text, objective, category):
    monkeypatch.setenv("INTENT_ML", "0")
    assert objective not in objectives(parser.analyze(text))
    monkeypatch.setenv("INTENT_ML", "1")
    a = parser.analyze(text)
    obj = objectives(a)[objective]
    assert [e.source for e in obj.evidence] == ["model"]
    assert a.classification.category == category


def test_model_does_not_double_count_rule_hits(parser):
    a = parser.analyze("Traffic from R1 to R7 with low latency")
    assert [e.source for e in objectives(a)["MINIMIZE_LATENCY"].evidence] == ["explicit"]


def test_model_respects_rule_negation(parser):
    a = parser.analyze("from R1 to R7, we don't care about low latency, maximize bandwidth")
    assert "MINIMIZE_LATENCY" not in objectives(a)


def test_model_respects_dismissed_metric(parser):
    a = parser.analyze("Traffic from R1 to R7, throughput is not important")
    assert "MAXIMIZE_BANDWIDTH" not in objectives(a)


def test_model_skipped_for_non_network_text(parser):
    assert not parser.analyze("what's the weather like").classification.objectives


def test_disabled_model_returns_nothing(monkeypatch):
    monkeypatch.setenv("INTENT_ML", "0")
    assert M.predict("Traffic from R1 to R7 with minimal lag") == {}


def test_unreadable_model_file_falls_back_to_training(monkeypatch, tmp_path):
    bad = tmp_path / "broken.joblib"
    bad.write_bytes(b"not a model")
    monkeypatch.setattr(M, "MODEL_PATH", str(bad))
    monkeypatch.setattr(M, "TRAIN_SIZE", 600)
    monkeypatch.setattr(M, "_model", None)
    monkeypatch.setattr(M, "_load_failed", False)
    assert M.get_model() is not None
    assert set(M.predict("Traffic from R1 to R7 with low latency")) == set(OBJECTIVES)


def test_masking_hides_routers_and_numbers():
    assert M.mask("From R1 to router 7 under 20 ms") == "from router to router under num ms"


def test_dataset_is_deterministic_and_held_out():
    assert generate(5, "train", 1) == generate(5, "train", 1)
    from backend.intent_engine.ml.dataset import PHRASES
    for obj, banks in PHRASES.items():
        assert not set(banks["train"]) & set(banks["unseen"]), obj
