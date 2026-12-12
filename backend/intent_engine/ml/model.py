"""Load, train and run the objective model.

The model is a TF-IDF (word 1-3 grams + character 2-5 grams) one-vs-rest
logistic regression. Router names and numbers are masked first, so it learns
the wording of the goal, not which routers or values appeared in training.

``predict(text)`` returns {objective: probability}. When scikit-learn is missing,
or ``INTENT_ML=0``, it returns {} and the parser behaves exactly as the rules do.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from typing import Dict, List, Optional, Sequence

from .dataset import OBJECTIVES, generate

log = logging.getLogger(__name__)

MODEL_PATH = os.path.join(os.path.dirname(__file__), "objective_model.joblib")
THRESHOLD = 0.5
TRAIN_SIZE = 6000
SEED = 7

_ROUTER = re.compile(r"\b(?:(?:router|node)\s+(?:R|PE|CE|N)?-?\d{1,3}|(?:R|PE|CE|N)-?\d{1,3})\b", re.IGNORECASE)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")

_lock = threading.Lock()
_model = None
_load_failed = False


def mask(text: str) -> str:
    return " ".join(_NUMBER.sub(" NUM ", _ROUTER.sub(" ROUTER ", text)).lower().split())


def build_pipeline():
    from sklearn.linear_model import LogisticRegression
    from sklearn.multiclass import OneVsRestClassifier
    from sklearn.pipeline import FeatureUnion, Pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer

    features = FeatureUnion([
        ("words", TfidfVectorizer(ngram_range=(1, 3), min_df=2, sublinear_tf=True, max_features=20000)),
        ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True,
                                  max_features=30000)),
    ])
    clf = OneVsRestClassifier(LogisticRegression(C=8.0, max_iter=2000, class_weight="balanced"))
    return Pipeline([("features", features), ("clf", clf)])


def fit(samples: Sequence) -> object:
    from sklearn.preprocessing import MultiLabelBinarizer

    texts = [mask(t) for t, _ in samples]
    mlb = MultiLabelBinarizer(classes=OBJECTIVES)
    y = mlb.fit_transform([labels for _, labels in samples])
    pipe = build_pipeline()
    pipe.fit(texts, y)
    return pipe


def train_default():
    return fit(generate(TRAIN_SIZE, "train", SEED))


def _enabled() -> bool:
    return os.environ.get("INTENT_ML", "1").lower() not in ("0", "false", "no", "off")


def get_model():
    """The loaded model, retraining in memory if the saved file can't be read (e.g. another sklearn version)."""
    global _model, _load_failed
    if _model is not None or _load_failed:
        return _model
    with _lock:
        if _model is not None or _load_failed:
            return _model
        try:
            import joblib
        except ImportError:
            _load_failed = True
            log.warning("scikit-learn/joblib not installed; intent parser runs rules only.")
            return None
        try:
            _model = joblib.load(MODEL_PATH)
        except Exception as exc:  # missing file or incompatible scikit-learn version
            log.info("Objective model not loaded (%s); training it in memory.", exc)
            try:
                _model = train_default()
            except Exception as exc2:
                log.warning("Objective model unavailable (%s); intent parser runs rules only.", exc2)
                _load_failed = True
        return _model


def predict(text: str) -> Dict[str, float]:
    if not _enabled():
        return {}
    model = get_model()
    if model is None:
        return {}
    probs = model.predict_proba([mask(text)])[0]
    return {obj: float(p) for obj, p in zip(OBJECTIVES, probs)}


def predict_labels(texts: List[str], model=None, threshold: float = THRESHOLD) -> List[List[str]]:
    model = model or get_model()
    probs = model.predict_proba([mask(t) for t in texts])
    return [[o for o, p in zip(OBJECTIVES, row) if p >= threshold] for row in probs]
