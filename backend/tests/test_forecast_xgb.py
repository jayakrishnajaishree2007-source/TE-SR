import pickle
import random

from backend.intent_engine.forecast import XGBLabelClassifier
from backend.intent_engine.forecast_train import make_model, score


def test_xgb_wrapper_speaks_the_forecaster_labels_and_pickles():
    rnd = random.Random(1)
    X = [[rnd.random(), rnd.random()] for _ in range(300)]
    y = ["FAIL" if a > 0.8 else "DEGRADE" if b > 0.8 else "OK" for a, b in X]
    m = XGBLabelClassifier(n_estimators=20, n_jobs=1).fit(X, y)
    assert list(m.classes_) == ["DEGRADE", "FAIL", "OK"]
    assert m.predict([[0.95, 0.1]])[0] == "FAIL"
    p = pickle.loads(pickle.dumps(m)).predict_proba([[0.1, 0.1]])
    assert p.shape == (1, 3) and abs(p.sum() - 1) < 1e-6


def test_both_algorithms_build_and_the_better_pr_auc_wins():
    assert make_model("hgb").__class__.__name__ == "HistGradientBoostingClassifier"
    assert isinstance(make_model("xgb"), XGBLabelClassifier)
    ev = {"FAIL": {"flagged_before": 3}, "false_alarms_per_link_hour": 2.0}
    a = {"model": {"trouble_pr_auc": 0.19, "events": ev}}
    b = {"model": {"trouble_pr_auc": 0.18, "events": dict(ev, FAIL={"flagged_before": 9})}}
    assert score(a) > score(b)
