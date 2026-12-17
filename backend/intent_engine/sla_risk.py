"""SLA breach risk model and telemetry anomaly detector for the assurance engine.

Two learned models, both trained on recorded lab telemetry (``sla_risk_train.py``):

* **SLA breach risk** (intent level): from the hops of a deployed path and the intent's own limits, the
  probability that the intent's SLA is breached in the near future while it is still met now. It looks at
  every hop (trends of utilisation, loss, RTT, queue drops, recent flaps), at the *headroom* left against the
  intent's limits (path RTT vs max latency, path loss vs max loss, free bandwidth vs demand) and at the link
  forecaster's view of the path. The link forecaster only says "this link is in trouble"; this model says
  "this intent is about to break", which depends on how much headroom the intent has.
* **Telemetry anomaly detector** (link level): an IsolationForest trained only on healthy periods. It flags a
  link whose behaviour is unlike anything seen while the network was healthy, even when no single threshold
  is crossed.

The models predict gradual trouble (rising load, loss, delay, an unstable link). A sudden cut has no warning;
that case is left to BFD + TI-LFA on the routers. No fixed warning time is promised.

Feature and label code here is shared by training and the live engine, so both see the same numbers.
"""

from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Sequence

from .forecast import FEATURES as LINK_FEATURES
from .forecast import link_features

DEFAULT_MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ml", "sla_risk_model.joblib")

# Path SLA rules: the same rules the assurance checks apply, written on link telemetry.
UTIL_VIOLATED_PCT = 95.0
UNREACHABLE_LOSS_PCT = 99.0

PATH_FEATURES = [
    "hops",
    # worst hop now / in the window
    "max_util_now", "max_util_mean", "max_util_slope", "max_util_std",
    "max_loss_now", "max_loss_mean", "max_loss_slope", "max_loss_nonzero_frac",
    "max_rtt_ratio_now", "max_rtt_ratio_max", "max_rtt_slope",
    "max_drop_rate_now", "max_drop_rate_mean", "max_backlog_kb_now", "max_err_rate_mean",
    "max_down_frac", "sum_down_transitions", "min_secs_since_down",
    # path totals
    "path_rtt_ms", "path_loss_pct", "min_capacity_log",
    # headroom against the intent's own limits (1.0 = no limit set)
    "lat_used_frac", "loss_used_frac", "util_used_frac", "bw_free_frac",
    "has_latency_limit", "has_loss_limit",
    # the link forecaster's view of the path (0 when it is off)
    "fc_p_trouble_path", "fc_p_trouble_max",
]

# Anomaly detector inputs: per-link behaviour, without capacity / sample-count bookkeeping.
ANOMALY_FEATURES = [f for f in LINK_FEATURES if f not in ("samples", "log_capacity", "up_now", "secs_since_down")]


def path_loss_pct(losses: Sequence[float]) -> float:
    ok = 1.0
    for x in losses:
        ok *= 1.0 - min(100.0, max(0.0, x or 0.0)) / 100.0
    return 100.0 * (1.0 - ok)


def path_state(points: Sequence[Dict[str, Any]], limits: Dict[str, Any]) -> str:
    """'VIOLATED' or 'OK' for one instant: ``points`` holds the latest point of every hop link."""
    if any(p.get("up") == 0.0 for p in points):
        return "VIOLATED"
    loss = path_loss_pct([p.get("loss") or 0.0 for p in points])
    if loss >= UNREACHABLE_LOSS_PCT:
        return "VIOLATED"
    if limits.get("max_packet_loss_pct") is not None and loss > limits["max_packet_loss_pct"]:
        return "VIOLATED"
    rtt = sum((p.get("rtt") or 0.0) for p in points)
    if limits.get("max_latency_ms") is not None and rtt > limits["max_latency_ms"]:
        return "VIOLATED"
    util = max((p.get("util") or 0.0) for p in points) if points else 0.0
    lim_u = limits.get("max_utilization_pct")
    if util >= UTIL_VIOLATED_PCT or (lim_u is not None and util > lim_u):
        return "VIOLATED"
    return "OK"


def path_features(hop_feats: List[Dict[str, float]], hop_last: List[Dict[str, Any]], limits: Dict[str, Any],
                  fc_p_hops: Optional[List[float]] = None) -> Dict[str, float]:
    """Path feature vector from per-hop link features (forecast.link_features) and each hop's latest point."""
    if not hop_feats:
        raise ValueError("path has no hop telemetry")
    mx = lambda k: max(f[k] for f in hop_feats)  # noqa: E731
    rtt = sum((p.get("rtt") or 0.0) for p in hop_last)
    loss = path_loss_pct([p.get("loss") or 0.0 for p in hop_last])
    util = max((p.get("util") or 0.0) for p in hop_last)
    caps = [p.get("cap") or 1000.0 for p in hop_last]
    cap = min(caps)
    used_mbps = max(((p.get("util") or 0.0) / 100.0) * (p.get("cap") or 1000.0) for p in hop_last)
    lat, lo = limits.get("max_latency_ms"), limits.get("max_packet_loss_pct")
    lim_u = limits.get("max_utilization_pct") or UTIL_VIOLATED_PCT
    need = limits.get("min_bandwidth_mbps")
    fc = [x for x in (fc_p_hops or []) if x is not None]
    ok = 1.0
    for x in fc:
        ok *= 1.0 - x
    return {
        "hops": float(len(hop_feats)),
        "max_util_now": mx("util_now"), "max_util_mean": mx("util_mean"), "max_util_slope": mx("util_slope"),
        "max_util_std": mx("util_std"),
        "max_loss_now": mx("loss_now"), "max_loss_mean": mx("loss_mean"), "max_loss_slope": mx("loss_slope"),
        "max_loss_nonzero_frac": mx("loss_nonzero_frac"),
        "max_rtt_ratio_now": mx("rtt_ratio_now"), "max_rtt_ratio_max": mx("rtt_ratio_max"),
        "max_rtt_slope": mx("rtt_slope"),
        "max_drop_rate_now": mx("drop_rate_now"), "max_drop_rate_mean": mx("drop_rate_mean"),
        "max_backlog_kb_now": mx("backlog_kb_now"), "max_err_rate_mean": mx("err_rate_mean"),
        "max_down_frac": mx("down_frac"), "sum_down_transitions": sum(f["down_transitions"] for f in hop_feats),
        "min_secs_since_down": min(f["secs_since_down"] for f in hop_feats),
        "path_rtt_ms": rtt, "path_loss_pct": loss, "min_capacity_log": math.log10(max(1.0, cap)),
        "lat_used_frac": min(5.0, rtt / lat) if lat else 0.0,
        "loss_used_frac": min(5.0, loss / lo) if lo else 0.0,
        "util_used_frac": min(5.0, util / lim_u),
        "bw_free_frac": max(-5.0, (cap - used_mbps - need) / cap) if need else max(0.0, (cap - used_mbps) / cap),
        "has_latency_limit": 1.0 if lat else 0.0, "has_loss_limit": 1.0 if lo else 0.0,
        "fc_p_trouble_path": 1.0 - ok if fc else 0.0, "fc_p_trouble_max": max(fc) if fc else 0.0,
    }


def explain(f: Dict[str, float]) -> List[str]:
    """Plain-language drivers of a high risk, from the features (largest first, at most 3)."""
    out = []
    if f.get("lat_used_frac", 0) >= 0.6:
        out.append((f["lat_used_frac"], f"path delay uses {f['lat_used_frac']:.0%} of the latency limit"))
    if f.get("loss_used_frac", 0) >= 0.5:
        out.append((f["loss_used_frac"], f"path loss uses {f['loss_used_frac']:.0%} of the loss limit"))
    if f.get("max_util_now", 0) >= 60 or f.get("max_util_slope", 0) > 0.5:
        out.append((f["max_util_now"] / 100, f"busiest hop at {f['max_util_now']:.0f}% and "
                                            f"{'rising' if f.get('max_util_slope', 0) > 0.1 else 'steady'}"))
    if f.get("max_loss_mean", 0) > 0:
        out.append((0.8, f"packet loss seen on a hop (mean {f['max_loss_mean']:.1f}%)"))
    if f.get("max_rtt_ratio_now", 1) >= 3:
        out.append((0.7, f"a hop's delay is {f['max_rtt_ratio_now']:.0f}x its normal"))
    if f.get("sum_down_transitions", 0) > 0 or f.get("min_secs_since_down", 600) < 120:
        out.append((0.9, "a hop went down recently (unstable link)"))
    if f.get("fc_p_trouble_max", 0) >= 0.25:
        out.append((f["fc_p_trouble_max"], f"link forecaster sees trouble building ({f['fc_p_trouble_max']:.0%})"))
    return [t for _, t in sorted(out, key=lambda x: -x[0])[:3]]


class SlaRiskModel:
    """Loads ``sla_risk_model.joblib`` (if present) and scores deployed intents and their links."""

    def __init__(self, model_path: Optional[str] = None, bundle: Optional[Dict[str, Any]] = None):
        self.model_path = model_path or os.environ.get("SLA_RISK_MODEL") or DEFAULT_MODEL_PATH
        self.bundle, self.error = bundle, None
        if bundle is None and os.environ.get("SLA_RISK", "1") != "0":
            try:
                import joblib
                self.bundle = joblib.load(self.model_path)
            except Exception as exc:  # no model: the assurance checks run without it
                self.bundle, self.error = None, f"{type(exc).__name__}: {exc}"
        b = self.bundle or {}
        self.threshold = float(os.environ.get("SLA_RISK_THRESHOLD", b.get("threshold", 0.5)))
        self.anomaly_threshold = float(b.get("anomaly_threshold", 0.0))

    @property
    def available(self) -> bool:
        return self.bundle is not None

    def info(self) -> Dict[str, Any]:
        b = self.bundle or {}
        return {"available": self.available, "error": self.error, "model_path": self.model_path,
                "algorithm": b.get("algorithm"), "anomaly_algorithm": b.get("anomaly_algorithm"),
                "trained_at": b.get("trained_at"), "training": b.get("training"), "metrics": b.get("metrics"),
                "threshold": self.threshold, "anomaly_threshold": self.anomaly_threshold,
                "features": b.get("features"), "top_features": b.get("top_features")}

    def score(self, hop_points: List[List[Dict[str, Any]]], limits: Dict[str, Any],
              fc_p_hops: Optional[List[float]] = None, link_ids: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
        """Risk for one intent. ``hop_points``: per hop, that link's recent points (oldest first)."""
        if not self.available or not hop_points or any(not p for p in hop_points):
            return None
        feats = [link_features(p) for p in hop_points]
        f = path_features(feats, [p[-1] for p in hop_points], limits, fc_p_hops)
        names = self.bundle["features"]
        p = float(self.bundle["model"].predict_proba([[f[k] for k in names]])[0][1])
        out = {"p_breach": round(p, 4), "at_risk": p >= self.threshold, "threshold": self.threshold,
               "drivers": explain(f) if p >= self.threshold * 0.5 else [],
               "features": {k: round(v, 4) for k, v in f.items()}}
        iso = self.bundle.get("anomaly_model")
        if iso is not None:
            X = [[lf[k] for k in self.bundle["anomaly_features"]] for lf in feats]
            scores = [float(s) for s in iso.score_samples(X)]   # higher = more normal
            ids = link_ids or [f"hop{i + 1}" for i in range(len(scores))]
            flagged = [ids[i] for i, s in enumerate(scores) if s < self.anomaly_threshold]
            worst = min(range(len(scores)), key=lambda i: scores[i])
            out["anomaly"] = {"links": flagged, "worst_link": ids[worst], "worst_score": round(scores[worst], 4),
                              "threshold": round(self.anomaly_threshold, 4)}
        return out
