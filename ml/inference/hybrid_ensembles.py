#!/usr/bin/env python3
"""
Production Hybrid Ensemble Engine for Congestion Prediction
Implements Probability-Level Late Fusion for:
  1. XGBoost + MLP (Frozen weights: 70% XGB, 30% MLP)
  2. Random Forest + MLP (Frozen weights: 50% RF, 50% MLP)
  3. XGBoost + Random Forest (Frozen weights: 90% XGB, 10% RF)

Adheres strictly to canonical 20-feature input vector and frozen model checkpoints:
  - ml/model/xgboost_model.pkl
  - ml/model/random_forest_model.pkl
  - ml/model/mlp_model.pkl
  - ml/model/scaler.pkl (StandardScaler for MLP)
"""

import os
import json
import pickle
import numpy as np
import pandas as pd
from typing import Dict, Any, Union, List, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE_DIR, "model")

FEATURE_ORDER = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

CANONICAL_CLASSES = ["Low", "Medium", "High"]
CLASS_TO_IDX = {"Low": 0, "Medium": 1, "High": 2, "LOW": 0, "MEDIUM": 1, "HIGH": 2}
IDX_TO_CLASS = {0: "Low", 1: "Medium", 2: "High"}


class ModelRegistry:
    """Singleton loader for frozen base models and scaler."""
    _rf = None
    _xgb = None
    _mlp = None
    _scaler = None

    @classmethod
    def get_rf(cls):
        if cls._rf is None:
            path = os.path.join(MODEL_DIR, "random_forest_model.pkl")
            with open(path, "rb") as f:
                cls._rf = pickle.load(f)
        return cls._rf

    @classmethod
    def get_xgb(cls):
        if cls._xgb is None:
            path = os.path.join(MODEL_DIR, "xgboost_model.pkl")
            with open(path, "rb") as f:
                cls._xgb = pickle.load(f)
        return cls._xgb

    @classmethod
    def get_mlp(cls):
        if cls._mlp is None:
            path = os.path.join(MODEL_DIR, "mlp_model.pkl")
            with open(path, "rb") as f:
                cls._mlp = pickle.load(f)
        return cls._mlp

    @classmethod
    def get_scaler(cls):
        if cls._scaler is None:
            path = os.path.join(MODEL_DIR, "scaler.pkl")
            with open(path, "rb") as f:
                cls._scaler = pickle.load(f)
        return cls._scaler


class BaseHybridEnsemble:
    """Base class for two-model probability-level fusion."""
    def __init__(self, name: str, w1: float, w2: float):
        self.name = name
        total = w1 + w2
        self.w1 = float(w1 / total)
        self.w2 = float(w2 / total)
        self.classes_ = np.array([0, 1, 2], dtype=np.int64)
        self.feature_names_in_ = FEATURE_ORDER

    def _prepare_input(self, X: Union[pd.DataFrame, np.ndarray, List[Dict[str, float]]]) -> np.ndarray:
        if isinstance(X, pd.DataFrame):
            return X[FEATURE_ORDER].to_numpy(dtype=np.float32)
        elif isinstance(X, np.ndarray):
            if X.ndim == 1:
                return X.reshape(1, -1).astype(np.float32)
            return X.astype(np.float32)
        elif isinstance(X, list) and isinstance(X[0], dict):
            df = pd.DataFrame(X)
            return df[FEATURE_ORDER].to_numpy(dtype=np.float32)
        elif isinstance(X, dict):
            vec = [float(X.get(f, 0.0)) for f in FEATURE_ORDER]
            return np.array([vec], dtype=np.float32)
        else:
            raise ValueError(f"Unsupported input type: {type(X)}")

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray, List[Dict[str, float]]]) -> np.ndarray:
        raise NotImplementedError

    def predict(self, X: Union[pd.DataFrame, np.ndarray, List[Dict[str, float]]], return_strings: bool = True) -> np.ndarray:
        probs = self.predict_proba(X)
        pred_idx = np.argmax(probs, axis=1)
        if return_strings:
            return np.array([IDX_TO_CLASS[i] for i in pred_idx])
        return pred_idx

    def predict_dict(self, feature_dict: Dict[str, float]) -> Dict[str, Any]:
        """Predict for a single telemetry dictionary."""
        X = self._prepare_input(feature_dict)
        probs = self.predict_proba(X)[0]
        pred_idx = int(np.argmax(probs))
        pred_class = IDX_TO_CLASS[pred_idx]

        return {
            "hybrid_model": self.name,
            "prediction": pred_class,
            "predicted_congestion": pred_class.upper(),
            "confidence_pct": round(float(probs[pred_idx]) * 100.0, 2),
            "probabilities": {
                "Low": round(float(probs[0]), 4),
                "Medium": round(float(probs[1]), 4),
                "High": round(float(probs[2]), 4)
            },
            "weights": {
                "model1": round(self.w1, 2),
                "model2": round(self.w2, 2)
            }
        }


# ============================================================================
# HYBRID 1: XGBOOST + MLP
# ============================================================================
class XGBoostMLPHybrid(BaseHybridEnsemble):
    """
    Hybrid 1: XGBoost + Multi-Layer Perceptron (MLP)
    Combines gradient boosted decision trees with a 3-layer deep neural network.
    Default frozen validation weights: 70% XGBoost + 30% MLP.
    """
    def __init__(self, w_xgb: float = 0.70, w_mlp: float = 0.30):
        super().__init__(name="XGBoost + MLP Hybrid", w1=w_xgb, w2=w_mlp)
        self.xgb = ModelRegistry.get_xgb()
        self.mlp = ModelRegistry.get_mlp()
        self.scaler = ModelRegistry.get_scaler()

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray, List[Dict[str, float]]]) -> np.ndarray:
        X_raw = self._prepare_input(X)
        # XGBoost on raw inputs
        p_xgb = self.xgb.predict_proba(X_raw)
        # MLP on standardized inputs
        X_scaled = self.scaler.transform(X_raw)
        p_mlp = self.mlp.predict_proba(X_scaled)
        # Fused probabilities
        p_fused = (self.w1 * p_xgb) + (self.w2 * p_mlp)
        # Normalize sum
        return p_fused / np.sum(p_fused, axis=1, keepdims=True)


# ============================================================================
# HYBRID 2: RANDOM FOREST + MLP
# ============================================================================
class RandomForestMLPHybrid(BaseHybridEnsemble):
    """
    Hybrid 2: Random Forest + Multi-Layer Perceptron (MLP)
    Combines bagging forest ensemble with a 3-layer deep neural network.
    Default frozen validation weights: 50% Random Forest + 50% MLP.
    """
    def __init__(self, w_rf: float = 0.50, w_mlp: float = 0.50):
        super().__init__(name="Random Forest + MLP Hybrid", w1=w_rf, w2=w_mlp)
        self.rf = ModelRegistry.get_rf()
        self.mlp = ModelRegistry.get_mlp()
        self.scaler = ModelRegistry.get_scaler()

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray, List[Dict[str, float]]]) -> np.ndarray:
        X_raw = self._prepare_input(X)
        # Random Forest on raw inputs
        p_rf = self.rf.predict_proba(X_raw)
        # MLP on standardized inputs
        X_scaled = self.scaler.transform(X_raw)
        p_mlp = self.mlp.predict_proba(X_scaled)
        # Fused probabilities
        p_fused = (self.w1 * p_rf) + (self.w2 * p_mlp)
        # Normalize sum
        return p_fused / np.sum(p_fused, axis=1, keepdims=True)


# ============================================================================
# HYBRID 3: XGBOOST + RANDOM FOREST
# ============================================================================
class XGBoostRandomForestHybrid(BaseHybridEnsemble):
    """
    Hybrid 3: XGBoost + Random Forest
    Combines boosting and bagging tree ensembles.
    Default frozen validation weights: 90% XGBoost + 10% Random Forest.
    """
    def __init__(self, w_xgb: float = 0.90, w_rf: float = 0.10):
        super().__init__(name="XGBoost + Random Forest Hybrid", w1=w_xgb, w2=w_rf)
        self.xgb = ModelRegistry.get_xgb()
        self.rf = ModelRegistry.get_rf()

    def predict_proba(self, X: Union[pd.DataFrame, np.ndarray, List[Dict[str, float]]]) -> np.ndarray:
        X_raw = self._prepare_input(X)
        # XGBoost on raw inputs
        p_xgb = self.xgb.predict_proba(X_raw)
        # Random Forest on raw inputs
        p_rf = self.rf.predict_proba(X_raw)
        # Fused probabilities
        p_fused = (self.w1 * p_xgb) + (self.w2 * p_rf)
        # Normalize sum
        return p_fused / np.sum(p_fused, axis=1, keepdims=True)


# ============================================================================
# UNIFIED HYBRID FACTORY & DISPATCH
# ============================================================================
HYBRID_REGISTRY = {
    "xgboost_mlp": XGBoostMLPHybrid,
    "rf_mlp": RandomForestMLPHybrid,
    "xgboost_rf": XGBoostRandomForestHybrid,
    # Common alias variants
    "xgb_mlp": XGBoostMLPHybrid,
    "random_forest_mlp": RandomForestMLPHybrid,
    "xgb_rf": XGBoostRandomForestHybrid,
    "xgboost_random_forest": XGBoostRandomForestHybrid,
}


def get_hybrid_model(name: str, **kwargs) -> BaseHybridEnsemble:
    """Factory to instantiate any of the three hybrid architectures."""
    key = name.strip().lower().replace(" ", "_").replace("+", "_")
    if key in HYBRID_REGISTRY:
        return HYBRID_REGISTRY[key](**kwargs)
    raise ValueError(f"Unknown hybrid model '{name}'. Available: {list(HYBRID_REGISTRY.keys())}")


def save_hybrid_configs():
    """Export configuration metadata for all 3 hybrid models."""
    configs = {
        "xgboost_mlp": {
            "name": "XGBoost + MLP Hybrid",
            "model1": "XGBoost (xgboost_model.pkl)",
            "model2": "MLP Neural Network (mlp_model.pkl)",
            "preprocessing": "StandardScaler (scaler.pkl) applied to MLP only",
            "weights": {"xgboost": 0.70, "mlp": 0.30},
            "formula": "P = 0.70 * P_xgb + 0.30 * P_mlp",
            "validation_macro_f1": 0.9732,
            "validation_accuracy": 0.9687
        },
        "rf_mlp": {
            "name": "Random Forest + MLP Hybrid",
            "model1": "Random Forest (random_forest_model.pkl)",
            "model2": "MLP Neural Network (mlp_model.pkl)",
            "preprocessing": "StandardScaler (scaler.pkl) applied to MLP only",
            "weights": {"random_forest": 0.50, "mlp": 0.50},
            "formula": "P = 0.50 * P_rf + 0.50 * P_mlp",
            "validation_macro_f1": 0.9720,
            "validation_accuracy": 0.9675
        },
        "xgboost_rf": {
            "name": "XGBoost + Random Forest Hybrid",
            "model1": "XGBoost (xgboost_model.pkl)",
            "model2": "Random Forest (random_forest_model.pkl)",
            "preprocessing": "Raw tabular features passed directly to both tree models",
            "weights": {"xgboost": 0.90, "random_forest": 0.10},
            "formula": "P = 0.90 * P_xgb + 0.10 * P_rf",
            "validation_macro_f1": 0.9727,
            "validation_accuracy": 0.9681
        }
    }
    for key, cfg in configs.items():
        out_path = os.path.join(MODEL_DIR, f"hybrid_{key}_config.json")
        with open(out_path, "w") as f:
            json.dump(cfg, f, indent=2)
    print(f"✓ All 3 hybrid configuration files saved to {MODEL_DIR}")


if __name__ == "__main__":
    print("Testing All Three Hybrid Architectures...")
    save_hybrid_configs()

    sample_dict = {
        "traffic_demand_mbps": 1200.0,
        "throughput_mbps": 980.0,
        "bandwidth_mbps": 1000.0,
        "link_utilization_pct": 98.0,
        "packet_rate_pps": 150000.0,
        "active_flow_count": 2200.0,
        "flow_duration_sec": 75.0,
        "average_packet_size_bytes": 950.0,
        "latency_ms": 105.0,
        "rtt_ms": 210.0,
        "jitter_ms": 35.0,
        "packet_loss_pct": 1.1,
        "tx_errors": 8.0,
        "rx_errors": 7.0,
        "dropped_packets": 120.0,
        "queue_length_packets": 2200.0,
        "queue_size_bytes": 2000000.0,
        "queue_utilization_pct": 92.0,
        "queue_delay_ms": 55.0,
        "traffic_growth_rate_pct": 30.0
    }

    h1 = XGBoostMLPHybrid()
    h2 = RandomForestMLPHybrid()
    h3 = XGBoostRandomForestHybrid()

    print("\n--- Test Sample Predictions ---")
    print("1. XGBoost + MLP       :", h1.predict_dict(sample_dict))
    print("2. Random Forest + MLP :", h2.predict_dict(sample_dict))
    print("3. XGBoost + RF        :", h3.predict_dict(sample_dict))

