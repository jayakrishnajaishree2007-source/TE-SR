"""
evaluate_vanet_dataset.py
=========================
Evaluates all standalone models and hybrid ensembles on the 195,714-sample
real-world VANET mapped dataset and a 30,000-sample balanced stratified subset.
"""

import os
import sys
import json
import pickle
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, confusion_matrix

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE_DIR, "model")
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULTS_DIR = os.path.join(BASE_DIR, "results", "vanet_evaluation")
os.makedirs(RESULTS_DIR, exist_ok=True)

sys.path.append(os.path.join(BASE_DIR, "training"))
from train_upgraded_pipeline import PyTorchMLPWrapper, ModernMLP

# 1. Load Mapped Dataset
INPUT_CSV = os.path.join(DATA_DIR, "vanet_traffic_20_features_calibrated.csv")
print(f"Loading calibrated VANET dataset from: {INPUT_CSV}")
df = pd.read_csv(INPUT_CSV)
print(f"Total rows: {len(df):,}")

# Canonical Features
FEATURES = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

# Label Encoding
with open(os.path.join(MODEL_DIR, "label_encoder.json")) as f:
    le = json.load(f)
c2i = le.get("class_to_idx", le)
encode = lambda s: c2i.get(s, c2i.get(s.capitalize(), c2i.get(s.upper())))

# 2. Extract Subsets: Full (195,714) and Balanced 30,000 (10k Low / 10k Med / 10k High)
np.random.seed(42)
df['congestion_level_upper'] = df['congestion_level'].str.upper()
df_low = df[df['congestion_level_upper'] == 'LOW'].sample(10000, random_state=42)
df_med = df[df['congestion_level_upper'] == 'MEDIUM'].sample(10000, random_state=42)
df_high = df[df['congestion_level_upper'] == 'HIGH'].sample(10000, random_state=42)
df_30k = pd.concat([df_low, df_med, df_high]).sample(frac=1.0, random_state=42).reset_index(drop=True)

# 3. Load All Models
print("\nLoading models and scalers...")
# Scaler & Baseline Models
with open(os.path.join(MODEL_DIR, "scaler.pkl"), "rb") as f:
    scaler_base = pickle.load(f)
with open(os.path.join(MODEL_DIR, "random_forest_model.pkl"), "rb") as f:
    rf_base = pickle.load(f)
with open(os.path.join(MODEL_DIR, "xgboost_model.pkl"), "rb") as f:
    xgb_base = pickle.load(f)
with open(os.path.join(MODEL_DIR, "mlp_model.pkl"), "rb") as f:
    mlp_base = pickle.load(f)

# Upgraded Models & Scaler v2
with open(os.path.join(MODEL_DIR, "scaler_v2.pkl"), "rb") as f:
    scaler_v2 = pickle.load(f)
with open(os.path.join(MODEL_DIR, "xgboost_upgraded.pkl"), "rb") as f:
    xgb_up = pickle.load(f)
with open(os.path.join(MODEL_DIR, "mlp_upgraded_wrapper.pkl"), "rb") as f:
    mlp_up = pickle.load(f)
with open(os.path.join(MODEL_DIR, "xgb_mlp_stacking_meta.pkl"), "rb") as f:
    stacking_meta = pickle.load(f)

def engineer_features(d):
    d_out = d[FEATURES].copy()
    d_out['queue_congestion_pressure'] = d['queue_utilization_pct'] * d['queue_delay_ms']
    d_out['drop_intensity'] = d['dropped_packets'] / (d['packet_rate_pps'] + 1.0)
    d_out['flow_density'] = d['active_flow_count'] / (d['bandwidth_mbps'] + 1.0)
    d_out['queue_pressure_index'] = (d['queue_length_packets'] * d['queue_delay_ms']) / (d['average_packet_size_bytes'] + 1.0)
    return d_out.values.astype(np.float64)

def evaluate_suite(eval_df, name=""):
    print("\n" + "=" * 80)
    print(f"BENCHMARK SUITE: {name.upper()} (N = {len(eval_df):,})")
    print("=" * 80)
    
    y_true = np.array([encode(s) for s in eval_df['congestion_level']])
    
    # 20 Canonical Features (Baseline)
    X_base = eval_df[FEATURES].values.astype(np.float64)
    X_base_sc = scaler_base.transform(X_base)
    
    # 24 Engineered Features (Upgraded)
    X_v2 = engineer_features(eval_df)
    X_v2_sc = scaler_v2.transform(X_v2)
    
    # Proba Predictions
    P_rf = rf_base.predict_proba(X_base)
    P_xgb_base = xgb_base.predict_proba(X_base)
    P_mlp_base = mlp_base.predict_proba(X_base_sc)
    
    P_xgb_up = xgb_up.predict_proba(X_v2)
    P_mlp_up = mlp_up.predict_proba(X_v2_sc)
    
    # Ensembles
    # 1. Proposed Linear Baseline: 70% XGB + 30% MLP
    P_xgb_mlp_linear = 0.70 * P_xgb_base + 0.30 * P_mlp_base
    
    # 2. Random Forest + MLP (50/50)
    P_rf_mlp = 0.50 * P_rf + 0.50 * P_mlp_base
    
    # 3. XGBoost + RF (70/30)
    P_xgb_rf = 0.70 * P_xgb_base + 0.30 * P_rf
    
    # 4. Stacking Meta-Learner (C=500 on Upgraded Probabilities)
    X_meta = np.hstack([P_xgb_up, P_mlp_up])
    P_stacking = stacking_meta.predict_proba(X_meta)
    pred_stacking = stacking_meta.predict(X_meta)
    
    # 5. Proposed Soft Dynamic Confidence Gating (theta=0.85)
    xgb_max = np.max(P_xgb_up, axis=1)
    P_gated = np.where(xgb_max[:, None] >= 0.85, P_xgb_up, 0.40 * P_xgb_up + 0.60 * P_mlp_up)
    
    models = {
        "Proposed XGBoost + MLP (Dynamic Gating θ=0.85) 👑": (np.argmax(P_gated, axis=1), "Gated Ensemble Champion"),
        "XGBoost + MLP Stacking Meta-Learner 🥈": (pred_stacking, "Meta-Learner"),
        "Random Forest + MLP Hybrid (50/50) 🥉": (np.argmax(P_rf_mlp, axis=1), "Dual-Paradigm Baseline"),
        "XGBoost + Random Forest Hybrid (70/30)": (np.argmax(P_xgb_rf, axis=1), "Dual-Tree Ensemble"),
        "Proposed XGBoost + MLP Hybrid (70/30 Linear Baseline)": (np.argmax(P_xgb_mlp_linear, axis=1), "Linear Ensemble Baseline"),
        "Modern Deep MLP (Standalone Upgraded)": (np.argmax(P_mlp_up, axis=1), "Upgraded Neural Net"),
        "XGBoost Classifier (Standalone Upgraded)": (np.argmax(P_xgb_up, axis=1), "Upgraded GBDT"),
        "Random Forest (Standalone Baseline)": (np.argmax(P_rf, axis=1), "300 Bagged Trees"),
        "XGBoost Classifier (Standalone Baseline)": (np.argmax(P_xgb_base, axis=1), "Baseline GBDT"),
        "MLP Neural Network (Standalone Baseline)": (np.argmax(P_mlp_base, axis=1), "Baseline Perceptron")
    }
    
    results = []
    print(f"{'Model / Ensemble':<55} | {'Acc (%)':<8} | {'Macro F1':<8} | {'High Rec':<8} | {'High Prec':<9} | {'High as Low':<11}")
    print("-" * 115)
    for mname, (pred, role) in models.items():
        acc = accuracy_score(y_true, pred) * 100
        mf1 = f1_score(y_true, pred, average='macro') * 100
        rec = recall_score(y_true, pred, average=None) * 100
        prec = precision_score(y_true, pred, average=None) * 100
        cm = confusion_matrix(y_true, pred)
        high_rec = rec[2] if len(rec) > 2 else 0.0
        high_prec = prec[2] if len(prec) > 2 else 0.0
        high_as_low = cm[2, 0] if cm.shape == (3, 3) else 0
        
        results.append({
            "model": mname,
            "role": role,
            "total_samples": len(eval_df),
            "correct_samples": int(np.sum(pred == y_true)),
            "accuracy": round(acc, 3),
            "macro_f1": round(mf1, 3),
            "high_recall": round(high_rec, 2),
            "high_precision": round(high_prec, 2),
            "high_as_low": int(high_as_low)
        })
        print(f"{mname:<55} | {acc:>7.3f}% | {mf1:>7.3f}% | {high_rec:>7.2f}% | {high_prec:>8.2f}% | {high_as_low:>11}")
        
    res_df = pd.DataFrame(results)
    return res_df

if __name__ == "__main__":
    # Suite A: Full 195,714 records
    res_full = evaluate_suite(df, "Full 195,714-Record VANET Dataset")
    res_full.to_csv(os.path.join(RESULTS_DIR, "vanet_full_195k_results.csv"), index=False)
    
    # Suite B: Balanced 30,000 records (10k Low / 10k Med / 10k High)
    res_30k = evaluate_suite(df_30k, "Stratified Balanced 30,000-Sample Subset")
    res_30k.to_csv(os.path.join(RESULTS_DIR, "vanet_balanced_30k_results.csv"), index=False)
    
    print("\n[OK] Evaluation complete! Results saved in ml/results/vanet_evaluation/")
