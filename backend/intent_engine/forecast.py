"""Link health forecasting: predicts, per lab link, whether it will FAIL or DEGRADE within the next
``HORIZON_S`` seconds, from the recent history of live telemetry.

Why: the congestion model in ``backend/main.py`` classifies the *current* load of a path, and link
failure risk used to be a rule on the *current* state (down -> HIGH, lossy -> MEDIUM). Neither looks ahead.
This module learns the symptoms that come *before* trouble on this lab (rising loss, short flaps, queue
build-up in the shaped links, growing RTT, utilisation climbing towards capacity) so the controller can
move traffic before an SLA is broken instead of after.

Data flow
---------
* ``LabTelemetry.sample()`` produces snapshots (state, utilisation, RTT, loss, qdisc drops/backlog,
  interface errors per link). ``LinkHistory`` keeps the last few minutes of them per link.
* ``link_features()`` turns one link's window (last ``WINDOW_S`` seconds) into a fixed feature vector.
  The same function builds the training set (``forecast_train.py``) and the live inputs, so there is no
  train/serve skew.
* ``label_future()`` gives the training label: FAIL if the link is seen DOWN in (t, t+H], DEGRADE if it is
  seen congested/lossy/slow in (t, t+H], else OK. Labels come from what telemetry *observed*, not from the
  fault injector, so the model learns from the same signals it will see in production.
* ``LinkForecaster`` loads the trained model (``ml/link_forecast_model.joblib``) and returns per-link
  probabilities; ``path_forecast()`` combines the hops of a path.

The trained model is a gradient-boosted tree ensemble (scikit-learn HistGradientBoosting). Training data,
evaluation and how to retrain on your own lab: ``backend/intent_engine/ml/FORECAST.md``.
"""

from __future__ import annotations

import math
import os
import time
import threading
from collections import deque
from typing import Any, Deque, Dict, Iterable, List, Optional, Sequence

HORIZON_S = 30.0          # predict trouble this far ahead
WINDOW_S = 60.0           # look back this far
CLASSES = ["OK", "DEGRADE", "FAIL"]
# What counts as "degraded" when labelling the future (and in the live view)
DEGRADE_UTIL_PCT = 90.0
DEGRADE_LOSS_PCT = 5.0
DEGRADE_RTT_FACTOR = 5.0  # RTT this many times the link's own baseline ...
DEGRADE_RTT_MIN_MS = 5.0  # ... and at least this many ms above it (lab RTTs are ~0.1 ms when idle)

DEFAULT_MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ml", "link_forecast_model.joblib")

FEATURES = [
    "up_now", "util_now", "util_mean", "util_max", "util_slope", "util_std",
    "rtt_ratio_now", "rtt_ratio_max", "rtt_excess_ms_now", "rtt_slope",
    "loss_now", "loss_mean", "loss_max", "loss_slope", "loss_nonzero_frac",
    "drop_rate_now", "drop_rate_mean", "backlog_kb_now", "backlog_kb_mean",
    "err_rate_mean", "down_frac", "down_transitions", "secs_since_down", "samples", "log_capacity",
]


# ------------------------------------------------------------------ sample -> per-link point
def link_point(t: float, link: Dict[str, Any]) -> Dict[str, Any]:
    """The values of one link in one telemetry snapshot (what the history keeps)."""
    state = link.get("state")
    return {
        "t": float(t),
        "up": 1.0 if state == "UP" else (0.0 if state == "DOWN" else None),
        "util": link.get("utilization_pct"),
        "rtt": link.get("rtt_ms"),
        "loss": link.get("loss_pct"),
        "drops": link.get("qdisc_drops_per_s"),
        "backlog": link.get("qdisc_backlog_bytes"),
        "errs": link.get("errors_per_s"),
        "cap": link.get("capacity_mbps"),
    }


def _vals(points: Sequence[Dict[str, Any]], key: str) -> List[float]:
    return [float(p[key]) for p in points if p.get(key) is not None]


def _slope(points: Sequence[Dict[str, Any]], key: str) -> float:
    """Least-squares slope per 10 s."""
    xs = [(p["t"], float(p[key])) for p in points if p.get(key) is not None]
    if len(xs) < 2:
        return 0.0
    mt = sum(x for x, _ in xs) / len(xs)
    mv = sum(v for _, v in xs) / len(xs)
    den = sum((x - mt) ** 2 for x, _ in xs)
    if den <= 0:
        return 0.0
    return 10.0 * sum((x - mt) * (v - mv) for x, v in xs) / den


def rtt_baseline(points: Sequence[Dict[str, Any]], default: float = 0.1) -> float:
    """A link's own idle RTT: a low percentile of what it has shown (robust to queueing spikes)."""
    v = sorted(_vals(points, "rtt"))
    if not v:
        return default
    return max(0.01, v[int(0.1 * (len(v) - 1))])


def link_features(points: Sequence[Dict[str, Any]], now: Optional[float] = None,
                  baseline_rtt: Optional[float] = None, last_down_t: Optional[float] = None) -> Dict[str, float]:
    """Feature vector of one link at time ``now`` from its points (oldest first, any spacing).

    ``last_down_t``: when the link was last seen down, if that is older than ``points`` (training passes
    only the window); by default it is taken from ``points``."""
    if not points:
        raise ValueError("no telemetry points")
    now = points[-1]["t"] if now is None else now
    win = [p for p in points if now - WINDOW_S <= p["t"] <= now]
    if not win:
        win = [points[-1]]
    last = win[-1]
    base = baseline_rtt if baseline_rtt is not None else rtt_baseline(points)
    util = _vals(win, "util")
    loss = _vals(win, "loss")
    rtt = _vals(win, "rtt")
    drops = _vals(win, "drops")
    backlog = _vals(win, "backlog")
    errs = _vals(win, "errs")
    ups = [p["up"] for p in win if p.get("up") is not None]
    trans = sum(1 for a, b in zip(ups, ups[1:]) if a == 1.0 and b == 0.0)
    downs = [p["t"] for p in points if p.get("up") == 0.0 and p["t"] <= now]
    last_down = downs[-1] if downs else last_down_t
    since = min(600.0, now - last_down) if last_down is not None else 600.0
    mean = lambda v: sum(v) / len(v) if v else 0.0  # noqa: E731
    std = (lambda v: math.sqrt(sum((x - mean(v)) ** 2 for x in v) / len(v)) if len(v) > 1 else 0.0)
    rtt_now = last.get("rtt")
    cap = last.get("cap") or next((p["cap"] for p in reversed(win) if p.get("cap")), 1000.0)
    return {
        "up_now": 1.0 if last.get("up") in (1.0, None) else 0.0,
        "util_now": float(last["util"]) if last.get("util") is not None else (util[-1] if util else 0.0),
        "util_mean": mean(util), "util_max": max(util, default=0.0), "util_slope": _slope(win, "util"),
        "util_std": std(util),
        "rtt_ratio_now": (rtt_now / base) if rtt_now is not None else (max(rtt) / base if rtt else 1.0),
        "rtt_ratio_max": max(rtt) / base if rtt else 1.0,
        "rtt_excess_ms_now": max(0.0, (rtt_now if rtt_now is not None else base) - base),
        "rtt_slope": _slope(win, "rtt"),
        "loss_now": float(last["loss"]) if last.get("loss") is not None else 0.0,
        "loss_mean": mean(loss), "loss_max": max(loss, default=0.0), "loss_slope": _slope(win, "loss"),
        "loss_nonzero_frac": (sum(1 for x in loss if x > 0) / len(loss)) if loss else 0.0,
        "drop_rate_now": float(last["drops"]) if last.get("drops") is not None else 0.0,
        "drop_rate_mean": mean(drops),
        "backlog_kb_now": float(last["backlog"]) / 1000.0 if last.get("backlog") is not None else 0.0,
        "backlog_kb_mean": mean(backlog) / 1000.0,
        "err_rate_mean": mean(errs),
        "down_frac": (1.0 - mean(ups)) if ups else 0.0,
        "down_transitions": float(trans),
        "secs_since_down": since,
        "samples": float(len(win)),
        "log_capacity": math.log10(max(1.0, float(cap))),
    }


def degraded(point: Dict[str, Any], baseline_rtt: float) -> bool:
    """Is the link congested, lossy or slow in this point (UP but not usable for an SLA)?"""
    if point.get("up") != 1.0:
        return False
    if (point.get("util") or 0.0) >= DEGRADE_UTIL_PCT:
        return True
    if (point.get("loss") or 0.0) >= DEGRADE_LOSS_PCT:
        return True
    rtt = point.get("rtt")
    return rtt is not None and rtt >= max(DEGRADE_RTT_FACTOR * baseline_rtt, baseline_rtt + DEGRADE_RTT_MIN_MS)


def label_future(points: Sequence[Dict[str, Any]], i: int, baseline_rtt: float, horizon: float = HORIZON_S) -> Optional[str]:
    """Training label for point ``i``: what the link does in (t, t+horizon]. None if the future isn't covered."""
    t = points[i]["t"]
    if points[-1]["t"] < t + horizon:
        return None
    fut = []
    for p in points[i + 1:]:
        if p["t"] > t + horizon:
            break
        fut.append(p)
    if not fut:
        return None
    if any(p.get("up") == 0.0 for p in fut):
        return "FAIL"
    if any(degraded(p, baseline_rtt) for p in fut):
        return "DEGRADE"
    return "OK"



# ------------------------------------------------------------------ XGBoost with the forecaster's string labels
try:
    from sklearn.base import BaseEstimator, ClassifierMixin
except ImportError:  # pragma: no cover - sklearn is needed to load any trained model anyway
    BaseEstimator, ClassifierMixin = object, object


class XGBLabelClassifier(ClassifierMixin, BaseEstimator):
    """XGBoost multi-class model that takes and returns the labels OK / DEGRADE / FAIL like sklearn models do
    (XGBClassifier itself wants 0..n-1). Defined here so a saved bundle loads wherever the forecaster runs."""

    def __init__(self, n_estimators=300, learning_rate=0.06, max_depth=6, subsample=0.9, colsample_bytree=0.9,
                 reg_lambda=1.0, min_child_weight=1.0, random_state=7, n_jobs=4):
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.max_depth = max_depth
        self.subsample = subsample
        self.colsample_bytree = colsample_bytree
        self.reg_lambda = reg_lambda
        self.min_child_weight = min_child_weight
        self.random_state = random_state
        self.n_jobs = n_jobs

    def fit(self, X, y, sample_weight=None):
        import numpy as np
        from xgboost import XGBClassifier
        self.classes_ = np.array(sorted(set(y)))
        idx = {c: i for i, c in enumerate(self.classes_)}
        self.booster_ = XGBClassifier(
            objective="multi:softprob", tree_method="hist", eval_metric="mlogloss",
            n_estimators=self.n_estimators, learning_rate=self.learning_rate, max_depth=self.max_depth,
            subsample=self.subsample, colsample_bytree=self.colsample_bytree, reg_lambda=self.reg_lambda,
            min_child_weight=self.min_child_weight, random_state=self.random_state, n_jobs=self.n_jobs)
        self.booster_.fit(np.asarray(X, dtype=float), np.array([idx[v] for v in y]), sample_weight=sample_weight)
        return self

    def predict_proba(self, X):
        import numpy as np
        return self.booster_.predict_proba(np.asarray(X, dtype=float))

    def predict(self, X):
        import numpy as np
        return self.classes_[np.argmax(self.predict_proba(X), axis=1)]

# ------------------------------------------------------------------ live history
class LinkHistory:
    """Rolling per-link history of telemetry snapshots (thread safe)."""

    def __init__(self, keep_s: float = 600.0):
        self.keep_s = keep_s
        self._pts: Dict[str, Deque[Dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def add(self, snap: Dict[str, Any]) -> None:
        t = float(snap.get("t") or 0)
        if not t or snap.get("trusted") is False:
            return
        with self._lock:
            for lid, l in (snap.get("links") or {}).items():
                q = self._pts.setdefault(lid, deque())
                if q and q[-1]["t"] >= t:
                    continue
                q.append(link_point(t, l))
                while q and q[0]["t"] < t - self.keep_s:
                    q.popleft()

    def points(self, link_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._pts.get(link_id, ()))

    def links(self) -> List[str]:
        with self._lock:
            return list(self._pts)


# ------------------------------------------------------------------ model
def _strip_models(c):
    """The training comparison (XGBoost vs HistGradientBoosting) without anything that is not plain JSON."""
    if not c:
        return None
    return {k: v for k, v in c.items() if k != "model"}


class LinkForecaster:
    """Loads the trained model; predicts P(OK / DEGRADE / FAIL within the horizon) per link."""

    CACHE_S = 1.5

    def __init__(self, history: Optional[LinkHistory] = None, model_path: Optional[str] = None, model: Any = None):
        self.history = history or LinkHistory()
        self.model_path = model_path or os.environ.get("LINK_FORECAST_MODEL", DEFAULT_MODEL_PATH)
        self.bundle: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        if model is not None:
            self.bundle = model if isinstance(model, dict) else {"model": model, "features": FEATURES,
                                                                 "classes": CLASSES}
        elif os.environ.get("LINK_FORECAST", "1") != "0":
            self._load()
        th = (self.bundle or {}).get("thresholds") or {}
        self.fail_threshold = float(os.environ.get("FORECAST_FAIL_THRESHOLD", th.get("FAIL", 0.5)))
        self.degrade_threshold = float(os.environ.get("FORECAST_DEGRADE_THRESHOLD", th.get("DEGRADE", 0.5)))

    def _load(self) -> None:
        try:
            import joblib
            self.bundle = joblib.load(self.model_path)
        except Exception as exc:  # model missing or unreadable: forecasting off, rules still apply
            self.bundle, self.error = None, f"{type(exc).__name__}: {exc}"

    @property
    def available(self) -> bool:
        return self.bundle is not None

    def info(self) -> Dict[str, Any]:
        b = self.bundle or {}
        return {"available": self.available, "error": self.error, "model_path": self.model_path,
                "horizon_s": b.get("horizon_s", HORIZON_S), "window_s": b.get("window_s", WINDOW_S),
                "classes": b.get("classes", CLASSES), "algorithm": b.get("algorithm"),
                "trained_at": b.get("trained_at"), "training": b.get("training"), "metrics": b.get("metrics"),
                "comparison": _strip_models(b.get("comparison")),
                "thresholds": {"FAIL": self.fail_threshold, "DEGRADE": self.degrade_threshold}}

    def predict_points(self, points: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not self.available or not points:
            return None
        f = link_features(points)
        names = self.bundle.get("features", FEATURES)
        probs = self.bundle["model"].predict_proba([[f[k] for k in names]])[0]
        classes = list(self.bundle.get("classes", CLASSES))
        p = {c: float(probs[i]) for i, c in enumerate(classes)}
        return self._verdict(p, f)

    def _verdict(self, p: Dict[str, float], f: Dict[str, float]) -> Dict[str, Any]:
        pf, pd = p.get("FAIL", 0.0), p.get("DEGRADE", 0.0)
        if f.get("up_now", 1.0) == 0.0:
            outlook = "DOWN"
        elif pf >= self.fail_threshold:
            outlook = "FAIL_PREDICTED"
        elif pd >= self.degrade_threshold:
            outlook = "DEGRADE_PREDICTED"
        elif pf + pd >= 0.25:
            outlook = "WATCH"
        else:
            outlook = "HEALTHY"
        return {"p_ok": round(p.get("OK", 0.0), 4), "p_degrade": round(pd, 4), "p_fail": round(pf, 4),
                "p_trouble": round(pf + pd, 4), "outlook": outlook, "features": {k: round(v, 4) for k, v in f.items()}}

    def predict_link(self, link_id: str) -> Optional[Dict[str, Any]]:
        # served from the batched, briefly cached predict_all: the assurance loop asks for many links per
        # cycle, and one model call per link made each cycle take tens of seconds
        return self.predict_all().get(link_id)

    def predict_all(self) -> Dict[str, Dict[str, Any]]:
        """Every link in one model call. One predict_proba per link cost ~0.4 s each (the one-vs-rest model
        starts a joblib round per call), so the dashboard waited ~20 s for 50 links; batched it is ~0.1 s.
        The result is cached for a moment, since several pages and the demo poll it every few seconds."""
        if not self.available:
            return {}
        now = time.monotonic()
        cached = getattr(self, "_all_cache", None)
        if cached and now - cached[0] < self.CACHE_S:
            return {k: dict(v) for k, v in cached[1].items()}
        ids, feats = [], []
        for lid in self.history.links():
            pts = self.history.points(lid)
            if pts:
                ids.append(lid)
                feats.append(link_features(pts))
        out: Dict[str, Dict[str, Any]] = {}
        if ids:
            names = self.bundle.get("features", FEATURES)
            classes = list(self.bundle.get("classes", CLASSES))
            probs = self.bundle["model"].predict_proba([[f[k] for k in names] for f in feats])
            for lid, f, row in zip(ids, feats, probs):
                r = self._verdict({c: float(row[i]) for i, c in enumerate(classes)}, f)
                r["link"] = lid
                out[lid] = r
        self._all_cache = (now, out)
        return {k: dict(v) for k, v in out.items()}

    def path_forecast(self, link_ids: Iterable[Optional[str]]) -> Optional[Dict[str, Any]]:
        """Combine the hops of a path: P(path in trouble) = 1 - prod(1 - p_trouble(hop))."""
        if not self.available:
            return None
        hops = []
        for lid in link_ids:
            if not lid:
                continue
            r = self.predict_link(lid)
            if r:
                hops.append({k: r[k] for k in ("link", "p_fail", "p_degrade", "p_trouble", "outlook")})
        if not hops:
            return None
        ok_f = ok_d = 1.0
        for h in hops:
            ok_f *= 1.0 - h["p_fail"]
            ok_d *= 1.0 - h["p_degrade"]
        worst = max(hops, key=lambda h: h["p_trouble"])
        p_fail, p_deg = 1.0 - ok_f, 1.0 - ok_d
        flagged = [h for h in hops if h["outlook"] in ("FAIL_PREDICTED", "DEGRADE_PREDICTED")]
        return {"p_fail": round(p_fail, 4), "p_degrade": round(p_deg, 4),
                "worst_link": worst["link"], "worst_outlook": worst["outlook"], "worst_p_trouble": worst["p_trouble"],
                "predicted_links": [h["link"] for h in flagged], "hops": hops,
                "horizon_s": (self.bundle or {}).get("horizon_s", HORIZON_S)}
