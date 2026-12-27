#!/usr/bin/env python3
"""
Reusable Hybrid XGBoost + MLP Prediction Engine
Applies:
  20 Selected Telemetry Features
  → XGBoost (GBDT) predict_proba()
  → StandardScaler → MLP (64, 32) predict_proba()
  → Weighted Late Probability Fusion: P_final = (W_xgb * P_xgb) + (W_mlp * P_mlp)
  → Argmax class selection (LOW / MEDIUM / HIGH)
"""

import os
import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODEL_DIR = os.path.join(BASE_DIR, "ml", "model")

XGB_PATH = os.path.join(MODEL_DIR, "xgboost_congestion_15min.json")
MLP_PATH = os.path.join(MODEL_DIR, "mlp_congestion_15min.joblib")
SCALER_PATH = os.path.join(MODEL_DIR, "mlp_scaler.joblib")
MEDIANS_PATH = os.path.join(MODEL_DIR, "training_medians.csv")

FEATURE_ORDER = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

CLASS_NAMES = ["LOW", "MEDIUM", "HIGH"]

# Singleton cache
_xgb_model = None
_mlp_model = None
_scaler = None
_medians = None


def load_hybrid_components():
    global _xgb_model, _mlp_model, _scaler, _medians
    if _xgb_model is None:
        _xgb_model = xgb.XGBClassifier()
        _xgb_model.load_model(XGB_PATH)

    if _mlp_model is None:
        _mlp_model = joblib.load(MLP_PATH)

    if _scaler is None:
        _scaler = joblib.load(SCALER_PATH)

    if _medians is None:
        if os.path.exists(MEDIANS_PATH):
            df_m = pd.read_csv(MEDIANS_PATH, index_col=0)
            _medians = df_m.iloc[:, 0].to_dict()
        else:
            _medians = {f: 0.0 for f in FEATURE_ORDER}

    return _xgb_model, _mlp_model, _scaler, _medians


def predict_hybrid(feature_input: dict, w_xgb: float = 0.70, w_mlp: float = 0.30) -> dict:
    """
    Given a feature dictionary containing the 20 network telemetry metrics,
    returns the fused hybrid prediction, class probabilities, and individual model priors.
    """
    xgb_m, mlp_m, scaler_m, medians_dict = load_hybrid_components()

    # Normalize weights so they sum to 1.0
    total_w = w_xgb + w_mlp
    w_xgb = w_xgb / total_w
    w_mlp = w_mlp / total_w

    # Clean and order feature vector
    clean_vec = {}
    for feat in FEATURE_ORDER:
        val = feature_input.get(feat)
        if val is None or (isinstance(val, float) and np.isnan(val)):
            val = medians_dict.get(feat, 0.0)
        clean_vec[feat] = float(val)

    df_feats = pd.DataFrame([clean_vec])[FEATURE_ORDER]

    # 1. XGBoost inference (raw features)
    xgb_probs = xgb_m.predict_proba(df_feats)[0]

    # 2. MLP inference (StandardScaler scaled features)
    scaled_feats = scaler_m.transform(df_feats)
    mlp_probs = mlp_m.predict_proba(scaled_feats)[0]

    # 3. Weighted Probability Fusion
    fused_probs = (w_xgb * xgb_probs) + (w_mlp * mlp_probs)
    fused_probs = fused_probs / np.sum(fused_probs)

    best_idx = int(np.argmax(fused_probs))
    pred_label = CLASS_NAMES[best_idx]

    return {
        "prediction": pred_label,
        "predicted_congestion": pred_label,
        "confidence_pct": round(float(fused_probs[best_idx]) * 100.0, 1),
        "probabilities": {
            CLASS_NAMES[i]: round(float(fused_probs[i]), 4)
            for i in range(len(CLASS_NAMES))
        },
        "xgb_probabilities": {
            CLASS_NAMES[i]: round(float(xgb_probs[i]), 4)
            for i in range(len(CLASS_NAMES))
        },
        "mlp_probabilities": {
            CLASS_NAMES[i]: round(float(mlp_probs[i]), 4)
            for i in range(len(CLASS_NAMES))
        },
        "weights_used": {
            "xgboost": round(float(w_xgb), 2),
            "mlp": round(float(w_mlp), 2)
        },
        "model": "Proposed XGBoost + MLP Hybrid Ensemble",
        "architecture": f"Weighted Late Probability Fusion ({int(w_xgb*100)}% XGBoost + {int(w_mlp*100)}% MLP)",
        "prediction_horizon": "15-Minute Imminent Link Congestion Warning",
        "inference": "REAL DUAL-MODEL HYBRID INFERENCE"
    }


if __name__ == "__main__":
    test_sample = {
        "traffic_demand_mbps": 850.0,
        "throughput_mbps": 820.0,
        "bandwidth_mbps": 1000.0,
        "link_utilization_pct": 85.0,
        "packet_rate_pps": 50000.0,
        "active_flow_count": 80.0,
        "flow_duration_sec": 120.0,
        "average_packet_size_bytes": 1200.0,
        "latency_ms": 25.0,
        "rtt_ms": 30.0,
        "jitter_ms": 4.0,
        "packet_loss_pct": 0.8,
        "tx_errors": 0.0,
        "rx_errors": 0.0,
        "dropped_packets": 20.0,
        "queue_length_packets": 300.0,
        "queue_size_bytes": 360000.0,
        "queue_utilization_pct": 70.0,
        "queue_delay_ms": 8.0,
        "traffic_growth_rate_pct": 12.0
    }
    result = predict_hybrid(test_sample)
    print("Test Hybrid Prediction Result:")
    import pprint
    pprint.pprint(result)

