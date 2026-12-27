"""
Hard Stress-Test Evaluation Script
===================================
Evaluates all 4 trained models on the independent 18,000-sample hard test dataset.
CRITICAL: No training, fitting, or fine-tuning happens here.
"""

import os
import json
import numpy as np
import pandas as pd
import xgboost as xgb
import joblib
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    classification_report, confusion_matrix
)

# ── Paths ────────────────────────────────────────────────────────────────
MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "model")
HARD_TEST_PATH = "/mnt/c/Users/jayak/.gemini/antigravity/brain/3ffb26ea-5117-400b-9652-3cd3e3039d16/.user_uploaded/media_1793883381514_2a20f450.xlsx"

FEATURE_ORDER = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

LABEL_MAP = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
LABEL_NAMES = ["LOW", "MEDIUM", "HIGH"]

# ── 1. Load Hard Test Dataset ────────────────────────────────────────────
print("=" * 80)
print("HARD STRESS-TEST EVALUATION")
print("=" * 80)

df = pd.read_excel(HARD_TEST_PATH)
print(f"\nDataset shape: {df.shape}")
print(f"Class distribution:\n{df['congestion_level'].value_counts().to_dict()}")

X_hard = df[FEATURE_ORDER].values
y_hard_str = df["congestion_level"].values
y_hard = np.array([LABEL_MAP[lbl.upper()] for lbl in y_hard_str])

print(f"Features shape: {X_hard.shape}")
print(f"Labels shape: {y_hard.shape}")
print(f"Any NaN in features: {np.isnan(X_hard).any()}")

# ── 2. Load All Trained Models ───────────────────────────────────────────
print("\n--- Loading trained models (NO retraining) ---")

# Random Forest
rf_model = joblib.load(f"{MODEL_DIR}/random_forest_congestion_15min.joblib")
print(f"✓ Random Forest loaded")

# XGBoost
xgb_model = xgb.XGBClassifier()
xgb_model.load_model(f"{MODEL_DIR}/xgboost_congestion_15min.json")
print(f"✓ XGBoost loaded")

# MLP + Scaler
mlp_model = joblib.load(f"{MODEL_DIR}/mlp_congestion_15min.joblib")
scaler = joblib.load(f"{MODEL_DIR}/mlp_scaler.joblib")
print(f"✓ MLP loaded")
print(f"✓ StandardScaler loaded (fitted on training data only)")

# Hybrid config
with open(f"{MODEL_DIR}/hybrid_config.json", "r") as f:
    hybrid_config = json.load(f)
w_xgb = hybrid_config["w_xgboost"]
w_mlp = hybrid_config["w_mlp"]
print(f"✓ Hybrid config loaded: XGBoost {w_xgb*100:.0f}% + MLP {w_mlp*100:.0f}%")

# ── 3. Scale features for MLP (transform ONLY) ──────────────────────────
X_hard_scaled = scaler.transform(X_hard)  # NEVER fit_transform!
print(f"\n✓ MLP features scaled using saved scaler (transform only, no fitting)")

# ── 4. Predict with all models ───────────────────────────────────────────
print("\n--- Running predictions ---")

# Random Forest
rf_pred = rf_model.predict(X_hard)
print(f"✓ Random Forest predictions: {len(rf_pred)} samples")

# XGBoost
xgb_pred = xgb_model.predict(X_hard)
xgb_proba = xgb_model.predict_proba(X_hard)
print(f"✓ XGBoost predictions: {len(xgb_pred)} samples, proba shape: {xgb_proba.shape}")

# MLP (on scaled data)
mlp_pred = mlp_model.predict(X_hard_scaled)
mlp_proba = mlp_model.predict_proba(X_hard_scaled)
print(f"✓ MLP predictions: {len(mlp_pred)} samples, proba shape: {mlp_proba.shape}")

# Hybrid (probability fusion)
hybrid_proba = (w_xgb * xgb_proba) + (w_mlp * mlp_proba)
hybrid_pred = np.argmax(hybrid_proba, axis=1)
print(f"✓ Hybrid predictions: {len(hybrid_pred)} samples (XGBoost {w_xgb*100:.0f}% + MLP {w_mlp*100:.0f}%)")


# ── 5. Evaluation Function ──────────────────────────────────────────────
def evaluate_model(name, y_true, y_pred):
    """Calculate all requested metrics for a model."""
    acc = accuracy_score(y_true, y_pred)
    
    prec_macro = precision_score(y_true, y_pred, average="macro", zero_division=0)
    rec_macro = recall_score(y_true, y_pred, average="macro", zero_division=0)
    f1_macro = f1_score(y_true, y_pred, average="macro", zero_division=0)
    
    prec_weighted = precision_score(y_true, y_pred, average="weighted", zero_division=0)
    rec_weighted = recall_score(y_true, y_pred, average="weighted", zero_division=0)
    f1_weighted = f1_score(y_true, y_pred, average="weighted", zero_division=0)
    
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2])
    cr = classification_report(y_true, y_pred, target_names=LABEL_NAMES, digits=4, zero_division=0)
    
    # Per-class metrics
    prec_per = precision_score(y_true, y_pred, average=None, labels=[0, 1, 2], zero_division=0)
    rec_per = recall_score(y_true, y_pred, average=None, labels=[0, 1, 2], zero_division=0)
    f1_per = f1_score(y_true, y_pred, average=None, labels=[0, 1, 2], zero_division=0)
    
    # Misclassification count per class
    total_misclassified = int(np.sum(y_true != y_pred))
    misclass_per = {}
    for i, cls_name in enumerate(LABEL_NAMES):
        mask = (y_true == i)
        wrong = int(np.sum(y_pred[mask] != i))
        misclass_per[cls_name] = wrong
    
    # Find hardest class
    hardest_class = LABEL_NAMES[int(np.argmin(f1_per))]
    
    results = {
        "accuracy": round(acc * 100, 2),
        "macro_precision": round(prec_macro * 100, 2),
        "macro_recall": round(rec_macro * 100, 2),
        "macro_f1": round(f1_macro * 100, 2),
        "weighted_precision": round(prec_weighted * 100, 2),
        "weighted_recall": round(rec_weighted * 100, 2),
        "weighted_f1": round(f1_weighted * 100, 2),
        "confusion_matrix": cm.tolist(),
        "total_misclassified": total_misclassified,
        "misclassified_per_class": misclass_per,
        "hardest_class": hardest_class,
        "per_class": {
            cls_name: {
                "precision": round(prec_per[i] * 100, 2),
                "recall": round(rec_per[i] * 100, 2),
                "f1": round(f1_per[i] * 100, 2)
            }
            for i, cls_name in enumerate(LABEL_NAMES)
        }
    }
    
    # Print results
    print(f"\n{'='*80}")
    print(f"  {name} — Hard Test Results (18,000 samples)")
    print(f"{'='*80}")
    print(f"  Accuracy:           {results['accuracy']:.2f}%")
    print(f"  Macro Precision:    {results['macro_precision']:.2f}%")
    print(f"  Macro Recall:       {results['macro_recall']:.2f}%")
    print(f"  Macro F1:           {results['macro_f1']:.2f}%")
    print(f"  Weighted Precision: {results['weighted_precision']:.2f}%")
    print(f"  Weighted Recall:    {results['weighted_recall']:.2f}%")
    print(f"  Weighted F1:        {results['weighted_f1']:.2f}%")
    print(f"\n  Total Misclassified: {results['total_misclassified']} / 18000")
    print(f"  Hardest Class:       {results['hardest_class']}")
    print(f"\n  Misclassifications per class:")
    for cls_name, cnt in misclass_per.items():
        print(f"    {cls_name}: {cnt} / 6000 wrong")
    print(f"\n  Per-class metrics:")
    print(f"    {'Class':<10} {'Precision':>10} {'Recall':>10} {'F1-Score':>10}")
    print(f"    {'-'*40}")
    for cls_name in LABEL_NAMES:
        pc = results['per_class'][cls_name]
        print(f"    {cls_name:<10} {pc['precision']:>9.2f}% {pc['recall']:>9.2f}% {pc['f1']:>9.2f}%")
    
    print(f"\n  Confusion Matrix:")
    print(f"    {'':>10} {'Pred LOW':>10} {'Pred MED':>10} {'Pred HIGH':>10}")
    for i, cls_name in enumerate(LABEL_NAMES):
        row = cm[i]
        print(f"    {cls_name:<10} {row[0]:>10} {row[1]:>10} {row[2]:>10}")
    
    print(f"\n  Classification Report:")
    print(cr)
    
    return results


# ── 6. Evaluate All Models ───────────────────────────────────────────────
all_results = {}

all_results["random_forest"] = evaluate_model("Random Forest (Baseline)", y_hard, rf_pred)
all_results["xgboost"] = evaluate_model("XGBoost", y_hard, xgb_pred)
all_results["mlp"] = evaluate_model("MLP (64, 32)", y_hard, mlp_pred)
all_results["hybrid"] = evaluate_model(f"XGBoost + MLP Hybrid ({w_xgb*100:.0f}/{w_mlp*100:.0f})", y_hard, hybrid_pred)


# ── 7. Final Comparison Table ────────────────────────────────────────────
print("\n" + "=" * 100)
print("  FINAL COMPARISON TABLE — Hard Stress-Test (18,000 samples)")
print("=" * 100)

header = f"{'Model':<35} {'Accuracy':>10} {'Macro P':>10} {'Macro R':>10} {'Macro F1':>10} {'Wt F1':>10} {'Misclass':>10}"
print(header)
print("-" * 100)

rows = [
    ("Random Forest (Baseline)",   all_results["random_forest"]),
    ("XGBoost",                    all_results["xgboost"]),
    ("MLP (64, 32)",               all_results["mlp"]),
    (f"Hybrid (XGB {w_xgb*100:.0f}% + MLP {w_mlp*100:.0f}%)", all_results["hybrid"]),
]
for name, r in rows:
    print(f"{name:<35} {r['accuracy']:>9.2f}% {r['macro_precision']:>9.2f}% {r['macro_recall']:>9.2f}% {r['macro_f1']:>9.2f}% {r['weighted_f1']:>9.2f}% {r['total_misclassified']:>10}")

# ── 8. Per-Class Difficulty Analysis ─────────────────────────────────────
print("\n" + "=" * 100)
print("  PER-CLASS DIFFICULTY ANALYSIS")
print("=" * 100)

for cls_name in LABEL_NAMES:
    print(f"\n  --- {cls_name} class (6000 samples) ---")
    header = f"  {'Model':<35} {'Precision':>10} {'Recall':>10} {'F1':>10} {'Misclass':>10}"
    print(header)
    print(f"  {'-'*75}")
    for model_name, key in [("Random Forest", "random_forest"), ("XGBoost", "xgboost"), 
                              ("MLP", "mlp"), ("Hybrid", "hybrid")]:
        pc = all_results[key]["per_class"][cls_name]
        mc = all_results[key]["misclassified_per_class"][cls_name]
        print(f"  {model_name:<35} {pc['precision']:>9.2f}% {pc['recall']:>9.2f}% {pc['f1']:>9.2f}% {mc:>10}")


# ── 9. Final Conclusions ─────────────────────────────────────────────────
print("\n" + "=" * 80)
print("  CONCLUSIONS")
print("=" * 80)

# Best accuracy
best_acc_key = max(all_results, key=lambda k: all_results[k]["accuracy"])
best_acc_name = {"random_forest": "Random Forest", "xgboost": "XGBoost", "mlp": "MLP", "hybrid": "Hybrid"}[best_acc_key]
print(f"\n  1. Highest Accuracy: {best_acc_name} ({all_results[best_acc_key]['accuracy']:.2f}%)")

# Best Macro F1
best_f1_key = max(all_results, key=lambda k: all_results[k]["macro_f1"])
best_f1_name = {"random_forest": "Random Forest", "xgboost": "XGBoost", "mlp": "MLP", "hybrid": "Hybrid"}[best_f1_key]
print(f"  2. Highest Macro F1: {best_f1_name} ({all_results[best_f1_key]['macro_f1']:.2f}%)")

# Hybrid vs XGBoost
hybrid_acc = all_results["hybrid"]["accuracy"]
xgb_acc = all_results["xgboost"]["accuracy"]
hybrid_f1 = all_results["hybrid"]["macro_f1"]
xgb_f1 = all_results["xgboost"]["macro_f1"]

if hybrid_acc > xgb_acc:
    print(f"  3. Hybrid OUTPERFORMS XGBoost on accuracy: {hybrid_acc:.2f}% vs {xgb_acc:.2f}%")
elif hybrid_acc == xgb_acc:
    print(f"  3. Hybrid MATCHES XGBoost on accuracy: {hybrid_acc:.2f}% vs {xgb_acc:.2f}%")
else:
    print(f"  3. Hybrid UNDERPERFORMS XGBoost on accuracy: {hybrid_acc:.2f}% vs {xgb_acc:.2f}%")

if hybrid_f1 > xgb_f1:
    print(f"     Hybrid OUTPERFORMS XGBoost on Macro F1: {hybrid_f1:.2f}% vs {xgb_f1:.2f}%")
elif hybrid_f1 == xgb_f1:
    print(f"     Hybrid MATCHES XGBoost on Macro F1: {hybrid_f1:.2f}% vs {xgb_f1:.2f}%")
else:
    print(f"     Hybrid UNDERPERFORMS XGBoost on Macro F1: {hybrid_f1:.2f}% vs {xgb_f1:.2f}%")

# Recommended model
best_overall_key = max(all_results, key=lambda k: (all_results[k]["accuracy"], all_results[k]["macro_f1"], all_results[k]["weighted_f1"]))
best_overall_name = {"random_forest": "Random Forest", "xgboost": "XGBoost", "mlp": "MLP", "hybrid": "Hybrid"}[best_overall_key]
print(f"\n  4. RECOMMENDED MODEL for proactive network traffic classification:")
print(f"     → {best_overall_name}")
print(f"       Accuracy: {all_results[best_overall_key]['accuracy']:.2f}%")
print(f"       Macro F1: {all_results[best_overall_key]['macro_f1']:.2f}%")
print(f"       Weighted F1: {all_results[best_overall_key]['weighted_f1']:.2f}%")

# Hardest class across models
print(f"\n  5. Hardest class to classify per model:")
for model_name, key in [("Random Forest", "random_forest"), ("XGBoost", "xgboost"), 
                          ("MLP", "mlp"), ("Hybrid", "hybrid")]:
    print(f"     {model_name}: {all_results[key]['hardest_class']}")


# ── 10. Save Results ─────────────────────────────────────────────────────
output = {
    "dataset": "hard_network_congestion_testing_dataset_20_features.xlsx",
    "total_samples": 18000,
    "class_distribution": {"LOW": 6000, "MEDIUM": 6000, "HIGH": 6000},
    "hybrid_weights": {"w_xgboost": w_xgb, "w_mlp": w_mlp},
    "results": all_results,
    "best_accuracy_model": best_acc_name,
    "best_macro_f1_model": best_f1_name,
    "recommended_model": best_overall_name
}

output_path = f"{MODEL_DIR}/hard_test_results.json"
with open(output_path, "w") as f:
    json.dump(output, f, indent=2)
print(f"\n✓ Results saved to: {output_path}")
print("=" * 80)

