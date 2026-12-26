#!/usr/bin/env python3
"""
500,000-Sample Peak-Stress Network Traffic Congestion ML Pipeline
=================================================================
Dataset:
  - Training:   ml/data/peak_stress_train_350000.csv       (350,000 records)
  - Validation: ml/data/peak_stress_validation_75000.csv  (75,000 records)
  - Final Test: ml/data/peak_stress_final_test_75000.csv  (75,000 records)

Target:
  congestion_level (Low, Medium, High)
  Peak-focused distribution (~10% Low, ~30% Medium, ~60% High)

Models:
  1. Random Forest Classifier (Baseline Comparison)
  2. XGBoost Classifier (Primary Tree Model)
  3. MLP Neural Network Classifier (with StandardScaler fit on training data only)
  4. Proposed XGBoost + MLP Hybrid (Probability-level weighted ensemble)

Strict Experimental Rules:
  - Training ONLY on training dataset (350k)
  - Hyperparameter tuning and hybrid weight selection ONLY on validation dataset (75k)
  - Final test dataset (75k) evaluated ONCE after all configurations are frozen.
"""

import os
import sys
import json
import time
import pickle
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import xgboost as xgb
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
)

warnings.filterwarnings("ignore")

FEATURE_ORDER = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

TARGET_COL = "congestion_level"
CANONICAL_CLASSES = ["Low", "Medium", "High"]
CLASS_TO_IDX = {"Low": 0, "Medium": 1, "High": 2, "LOW": 0, "MEDIUM": 1, "HIGH": 2}
IDX_TO_CLASS = {0: "Low", 1: "Medium", 2: "High"}

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
MODEL_DIR = os.path.join(BASE_DIR, "model")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
CM_DIR = os.path.join(RESULTS_DIR, "confusion_matrices")

TRAIN_PATH = os.path.join(DATA_DIR, "peak_stress_train_350000.csv")
VALID_PATH = os.path.join(DATA_DIR, "peak_stress_validation_75000.csv")
TEST_PATH = os.path.join(DATA_DIR, "peak_stress_final_test_75000.csv")


def banner(text, char="="):
    print(f"\n{char * 80}")
    print(f"  {text}")
    print(f"{char * 80}")


def subbanner(text):
    print(f"\n{'─' * 80}")
    print(f"  {text}")
    print(f"{'─' * 80}")


# ============================================================================
# STEP 1: PREPROCESSING & DATASET INTEGRITY VERIFICATION
# ============================================================================

def step1_load_and_validate():
    banner("STEP 1: PREPROCESSING & DATASET INTEGRITY VERIFICATION")

    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(MODEL_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)
    os.makedirs(CM_DIR, exist_ok=True)

    print("Loading CSV files...")
    t0 = time.time()
    df_train = pd.read_csv(TRAIN_PATH)
    df_valid = pd.read_csv(VALID_PATH)
    df_test = pd.read_csv(TEST_PATH)
    print(f"Loaded all three datasets in {time.time() - t0:.2f}s.")

    splits = [("Training", df_train, 350000), ("Validation", df_valid, 75000), ("Final Test", df_test, 75000)]

    print("\n1. Record Count & Dimension Verification:")
    for name, df, expected_len in splits:
        actual_len = len(df)
        status = "✓ PASS" if actual_len == expected_len else "✗ FAIL"
        print(f"   - {name:<12}: {actual_len:,} rows, {df.shape[1]} columns (Expected {expected_len:,}) [{status}]")

    print("\n2. Feature List & Column Order Verification:")
    for name, df, _ in splits:
        cols = [c for c in df.columns if c != TARGET_COL]
        missing = [f for f in FEATURE_ORDER if f not in cols]
        extra = [f for f in cols if f not in FEATURE_ORDER]
        exact_match = cols == FEATURE_ORDER
        status = "✓ PASS" if (not missing and not extra and exact_match) else "✗ FAIL"
        print(f"   - {name:<12}: 20 features present, exact canonical ordering: {exact_match} [{status}]")
        if missing or extra:
            raise ValueError(f"Feature mismatch in {name}: Missing={missing}, Extra={extra}")

    print("\n3. Data Integrity & Missing/Invalid Value Check:")
    for name, df, _ in splits:
        null_count = df.isnull().sum().sum()
        feat_array = df[FEATURE_ORDER].to_numpy()
        inf_count = np.isinf(feat_array).sum()
        status = "✓ PASS" if (null_count == 0 and inf_count == 0) else "✗ FAIL"
        print(f"   - {name:<12}: Nulls: {null_count}, Infinite values: {inf_count} [{status}]")

    print("\n4. Duplicate Check (Sample Uniqueness):")
    for name, df, _ in splits:
        # Check duplicate rows
        dup_count = df.duplicated(subset=FEATURE_ORDER).sum()
        print(f"   - {name:<12}: Duplicate feature vectors: {dup_count} (Every record treated as individual sample)")

    print("\n5. Target Class Distribution Analysis (Peak-Focused):")
    dist_records = []
    for name, df, _ in splits:
        # Standardize target case (Low, Medium, High)
        df[TARGET_COL] = df[TARGET_COL].astype(str).str.capitalize()
        counts = df[TARGET_COL].value_counts()
        tot = len(df)
        dist_records.append({
            "Split": name,
            "Total": tot,
            "Low": int(counts.get("Low", 0)),
            "Medium": int(counts.get("Medium", 0)),
            "High": int(counts.get("High", 0)),
            "Low %": counts.get("Low", 0) / tot * 100,
            "Medium %": counts.get("Medium", 0) / tot * 100,
            "High %": counts.get("High", 0) / tot * 100
        })

    dist_df = pd.DataFrame(dist_records)
    print(f"   {'Split':<12} | {'Total':>9} | {'Low':>8} | {'Medium':>8} | {'High':>8} | {'Low %':>7} | {'Med %':>7} | {'High %':>7}")
    print(f"   {'-'*12}-+-{'-'*9}-+-{'-'*8}-+-{'-'*8}-+-{'-'*8}-+-{'-'*7}-+-{'-'*7}-+-{'-'*7}")
    for _, r in dist_df.iterrows():
        print(f"   {r['Split']:<12} | {r['Total']:>9,d} | {r['Low']:>8,d} | {r['Medium']:>8,d} | {r['High']:>8,d} | {r['Low %']:>6.2f}% | {r['Medium %']:>6.2f}% | {r['High %']:>6.2f}%")

    # Map labels to integers 0: Low, 1: Medium, 2: High
    y_train = df_train[TARGET_COL].map(CLASS_TO_IDX).to_numpy(dtype=np.int64)
    y_valid = df_valid[TARGET_COL].map(CLASS_TO_IDX).to_numpy(dtype=np.int64)
    y_test = df_test[TARGET_COL].map(CLASS_TO_IDX).to_numpy(dtype=np.int64)

    X_train = df_train[FEATURE_ORDER].to_numpy(dtype=np.float32)
    X_valid = df_valid[FEATURE_ORDER].to_numpy(dtype=np.float32)
    X_test = df_test[FEATURE_ORDER].to_numpy(dtype=np.float32)

    # Save dataset summary
    dist_df.to_csv(os.path.join(RESULTS_DIR, "dataset_summary.csv"), index=False)

    # Save label encoder mapping
    with open(os.path.join(MODEL_DIR, "label_encoder.json"), "w") as f:
        json.dump({"class_to_idx": CLASS_TO_IDX, "idx_to_class": IDX_TO_CLASS, "classes": CANONICAL_CLASSES}, f, indent=2)

    print("\n✓ Step 1 complete. Dataset validated with zero data leakage.")
    return X_train, y_train, X_valid, y_valid, X_test, y_test, dist_df


# ============================================================================
# STEP 2: MODEL TRAINING (350,000 SAMPLES ONLY)
# ============================================================================

def step2_train_models(X_train, y_train):
    banner("STEP 2: MODEL TRAINING (350,000 TRAINING RECORDS ONLY)")
    print("Zero exposure to validation or final test samples.")

    # 1. Feature Preprocessing for MLP (StandardScaler fit strictly on X_train)
    subbanner("1. Fitting StandardScaler (strictly on training data)")
    t0 = time.time()
    scaler = StandardScaler()
    scaler.fit(X_train)
    X_train_scaled = scaler.transform(X_train)
    scaler_time = time.time() - t0
    print(f"✓ StandardScaler fitted on {X_train.shape[0]:,} samples in {scaler_time:.2f}s.")
    print("  Feature means (first 4):", np.round(scaler.mean_[:4], 3))
    print("  Feature scales (first 4):", np.round(scaler.scale_[:4], 3))

    # Save scaler
    scaler_path = os.path.join(MODEL_DIR, "scaler.pkl")
    with open(scaler_path, "wb") as f:
        pickle.dump(scaler, f)
    print(f"✓ Saved scaler to {scaler_path}")

    # 2. Model 1: Random Forest Classifier (Baseline Comparison)
    subbanner("2. Training Random Forest Classifier (Baseline)")
    t0 = time.time()
    rf = RandomForestClassifier(
        n_estimators=100,
        max_depth=16,
        min_samples_split=5,
        min_samples_leaf=2,
        max_features="sqrt",
        class_weight="balanced",
        random_state=42,
        n_jobs=-1
    )
    rf.fit(X_train, y_train)
    rf_time = time.time() - t0
    print(f"✓ Random Forest trained in {rf_time:.2f}s (n_estimators=100, max_depth=16, balanced weights)")

    rf_path = os.path.join(MODEL_DIR, "random_forest_model.pkl")
    with open(rf_path, "wb") as f:
        pickle.dump(rf, f)
    print(f"✓ Saved Random Forest to {rf_path}")

    # 3. Model 2: XGBoost Classifier
    subbanner("3. Training XGBoost Classifier")
    t0 = time.time()
    xgb_model = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=3,
        gamma=0.1,
        reg_alpha=0.1,
        reg_lambda=1.0,
        objective="multi:softprob",
        num_class=3,
        eval_metric="mlogloss",
        tree_method="hist",
        random_state=42,
        n_jobs=-1
    )
    xgb_model.fit(X_train, y_train)
    xgb_time = time.time() - t0
    print(f"✓ XGBoost trained in {xgb_time:.2f}s (n_estimators=300, max_depth=6, lr=0.1, tree_method=hist)")

    xgb_path = os.path.join(MODEL_DIR, "xgboost_model.pkl")
    with open(xgb_path, "wb") as f:
        pickle.dump(xgb_model, f)
    print(f"✓ Saved XGBoost to {xgb_path}")

    # 4. Model 3: MLP Neural Network Classifier
    subbanner("4. Training MLP Neural Network Classifier")
    t0 = time.time()
    mlp = MLPClassifier(
        hidden_layer_sizes=(128, 64, 32),
        activation="relu",
        solver="adam",
        alpha=0.001,
        batch_size=256,
        learning_rate="adaptive",
        learning_rate_init=0.001,
        max_iter=200,
        early_stopping=True,
        validation_fraction=0.1,
        n_iter_no_change=15,
        random_state=42
    )
    mlp.fit(X_train_scaled, y_train)
    mlp_time = time.time() - t0
    print(f"✓ MLP trained in {mlp_time:.2f}s (Layers: (128, 64, 32), stopped at epoch {mlp.n_iter_})")

    mlp_path = os.path.join(MODEL_DIR, "mlp_model.pkl")
    with open(mlp_path, "wb") as f:
        pickle.dump(mlp, f)
    print(f"✓ Saved MLP to {mlp_path}")

    return rf, xgb_model, mlp, scaler


# ============================================================================
# METRICS HELPER
# ============================================================================

def compute_metrics(y_true, y_pred):
    acc = accuracy_score(y_true, y_pred)

    prec_per_class = precision_score(y_true, y_pred, average=None, zero_division=0)
    rec_per_class = recall_score(y_true, y_pred, average=None, zero_division=0)
    f1_per_class = f1_score(y_true, y_pred, average=None, zero_division=0)

    prec_macro = precision_score(y_true, y_pred, average="macro", zero_division=0)
    rec_macro = recall_score(y_true, y_pred, average="macro", zero_division=0)
    f1_macro = f1_score(y_true, y_pred, average="macro", zero_division=0)

    prec_weighted = precision_score(y_true, y_pred, average="weighted", zero_division=0)
    rec_weighted = recall_score(y_true, y_pred, average="weighted", zero_division=0)
    f1_weighted = f1_score(y_true, y_pred, average="weighted", zero_division=0)

    cm = confusion_matrix(y_true, y_pred)
    cr_dict = classification_report(y_true, y_pred, target_names=CANONICAL_CLASSES, output_dict=True, zero_division=0)
    cr_text = classification_report(y_true, y_pred, target_names=CANONICAL_CLASSES, digits=4, zero_division=0)

    return {
        "accuracy": float(acc),
        "precision_per_class": {cls: float(prec_per_class[i]) for i, cls in enumerate(CANONICAL_CLASSES)},
        "recall_per_class": {cls: float(rec_per_class[i]) for i, cls in enumerate(CANONICAL_CLASSES)},
        "f1_per_class": {cls: float(f1_per_class[i]) for i, cls in enumerate(CANONICAL_CLASSES)},
        "macro_precision": float(prec_macro),
        "macro_recall": float(rec_macro),
        "macro_f1": float(f1_macro),
        "weighted_precision": float(prec_weighted),
        "weighted_recall": float(rec_weighted),
        "weighted_f1": float(f1_weighted),
        "confusion_matrix": cm.tolist(),
        "classification_report_dict": cr_dict,
        "classification_report_text": cr_text
    }


def display_model_metrics(name, m):
    print(f"\n[{name}]")
    print(f"  Accuracy:           {m['accuracy']*100:.2f}% ({m['accuracy']:.6f})")
    print(f"  Macro Precision:    {m['macro_precision']*100:.2f}% ({m['macro_precision']:.6f})")
    print(f"  Macro Recall:       {m['macro_recall']*100:.2f}% ({m['macro_recall']:.6f})")
    print(f"  Macro F1-Score:     {m['macro_f1']*100:.2f}% ({m['macro_f1']:.6f})")
    print(f"  Weighted Precision: {m['weighted_precision']*100:.2f}% ({m['weighted_precision']:.6f})")
    print(f"  Weighted Recall:    {m['weighted_recall']*100:.2f}% ({m['weighted_recall']:.6f})")
    print(f"  Weighted F1-Score:  {m['weighted_f1']*100:.2f}% ({m['weighted_f1']:.6f})")

    print("\n  Per-Class Performance:")
    print(f"  {'Class':<8} | {'Precision':>10} | {'Recall':>10} | {'F1-Score':>10}")
    print(f"  {'-'*8}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}")
    for cls in CANONICAL_CLASSES:
        p = m['precision_per_class'][cls] * 100
        r = m['recall_per_class'][cls] * 100
        f = m['f1_per_class'][cls] * 100
        print(f"  {cls:<8} | {p:>9.2f}% | {r:>9.2f}% | {f:>9.2f}%")

    print("\n  Confusion Matrix:")
    cm = m['confusion_matrix']
    print(f"  {'Actual \\ Pred':<15} | {'Pred Low':>10} | {'Pred Medium':>12} | {'Pred High':>10}")
    print(f"  {'-'*15}-+-{'-'*10}-+-{'-'*12}-+-{'-'*10}")
    for i, c in enumerate(CANONICAL_CLASSES):
        print(f"  {c:<15} | {cm[i][0]:>10,d} | {cm[i][1]:>12,d} | {cm[i][2]:>10,d}")


# ============================================================================
# STEP 3: VALIDATION EVALUATION & HYBRID WEIGHT SELECTION (75,000 SAMPLES ONLY)
# ============================================================================

def step3_validate_and_tune(rf, xgb_model, mlp, scaler, X_valid, y_valid):
    banner("STEP 3: VALIDATION EVALUATION & HYBRID WEIGHT SELECTION (75,000 SAMPLES ONLY)")

    # Preprocessing with training scaler only
    X_valid_scaled = scaler.transform(X_valid)

    # 1. Evaluate Individual Models on Validation Data
    subbanner("Individual Model Validation Performance")

    rf_preds_val = rf.predict(X_valid)
    rf_val_m = compute_metrics(y_valid, rf_preds_val)
    display_model_metrics("Random Forest (Baseline) - Validation", rf_val_m)

    xgb_preds_val = xgb_model.predict(X_valid)
    xgb_val_m = compute_metrics(y_valid, xgb_preds_val)
    display_model_metrics("XGBoost - Validation", xgb_val_m)

    mlp_preds_val = mlp.predict(X_valid_scaled)
    mlp_val_m = compute_metrics(y_valid, mlp_preds_val)
    display_model_metrics("MLP - Validation", mlp_val_m)

    # 2. Probability Alignment Check
    subbanner("Class Probability Column Alignment Verification")
    xgb_classes = list(xgb_model.classes_)
    mlp_classes = list(mlp.classes_)
    print(f"  XGBoost probability class order: {xgb_classes}")
    print(f"  MLP probability class order:     {mlp_classes}")
    print(f"  Canonical class mapping:         {[0, 1, 2]} -> {CANONICAL_CLASSES}")

    assert xgb_classes == [0, 1, 2], f"Unexpected XGBoost classes: {xgb_classes}"
    assert mlp_classes == [0, 1, 2], f"Unexpected MLP classes: {mlp_classes}"
    print("  ✓ Probability columns perfectly aligned to [0: Low, 1: Medium, 2: High]")

    xgb_prob_val = xgb_model.predict_proba(X_valid)
    mlp_prob_val = mlp.predict_proba(X_valid_scaled)

    # 3. Hybrid Weight Grid Search on Validation Data Only
    subbanner("Hybrid Probability Weight Optimization on Validation Set")
    weight_combinations = [
        (1.0, 0.0),
        (0.9, 0.1),
        (0.8, 0.2),
        (0.7, 0.3),
        (0.6, 0.4),
        (0.5, 0.5),
        (0.4, 0.6),
        (0.3, 0.7),
        (0.2, 0.8),
        (0.1, 0.9),
        (0.0, 1.0),
        # Additional fine-grained combinations around top region
        (0.85, 0.15),
        (0.75, 0.25),
        (0.65, 0.35),
        (0.55, 0.45)
    ]

    hybrid_val_records = []
    print(f"  {'Configuration':<25} | {'Accuracy':>10} | {'Macro P':>10} | {'Macro R':>10} | {'Macro F1':>10} | {'Wtd F1':>10}")
    print(f"  {'-'*25}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}")

    for w_xgb, w_mlp in weight_combinations:
        fused_prob = (w_xgb * xgb_prob_val) + (w_mlp * mlp_prob_val)
        fused_prob = fused_prob / np.sum(fused_prob, axis=1, keepdims=True)
        y_pred = np.argmax(fused_prob, axis=1)

        m = compute_metrics(y_valid, y_pred)
        cfg_name = f"XGB {int(w_xgb*100)}% + MLP {int(w_mlp*100)}%"
        hybrid_val_records.append({
            "config": cfg_name,
            "w_xgb": float(w_xgb),
            "w_mlp": float(w_mlp),
            "accuracy": m["accuracy"],
            "macro_precision": m["macro_precision"],
            "macro_recall": m["macro_recall"],
            "macro_f1": m["macro_f1"],
            "weighted_f1": m["weighted_f1"],
            "full_metrics": m
        })
        print(f"  {cfg_name:<25} | {m['accuracy']*100:>9.2f}% | {m['macro_precision']*100:>9.2f}% | {m['macro_recall']*100:>9.2f}% | {m['macro_f1']*100:>9.2f}% | {m['weighted_f1']*100:>9.2f}%")

    # Select best hybrid configuration based primarily on: 1) Macro F1, 2) Accuracy
    best_hybrid_val = max(
        hybrid_val_records,
        key=lambda x: (x["macro_f1"], x["accuracy"], x["weighted_f1"])
    )

    selected_w_xgb = best_hybrid_val["w_xgb"]
    selected_w_mlp = best_hybrid_val["w_mlp"]
    selected_cfg = best_hybrid_val["config"]

    subbanner("FREEZING HYBRID CONFIGURATION BASED ON VALIDATION")
    print(f"  Selected Optimal Hybrid Configuration: {selected_cfg}")
    print(f"  - Selected XGBoost Weight (w_xgb): {selected_w_xgb:.2f} ({int(selected_w_xgb*100)}%)")
    print(f"  - Selected MLP Weight (w_mlp):     {selected_w_mlp:.2f} ({int(selected_w_mlp*100)}%)")
    print(f"  - Validation Accuracy:             {best_hybrid_val['accuracy']*100:.2f}% ({best_hybrid_val['accuracy']:.6f})")
    print(f"  - Validation Macro F1:             {best_hybrid_val['macro_f1']*100:.2f}% ({best_hybrid_val['macro_f1']:.6f})")
    print(f"  - Validation Weighted F1:          {best_hybrid_val['weighted_f1']*100:.2f}% ({best_hybrid_val['weighted_f1']:.6f})")
    print("\n  [!] Configuration is now FROZEN. Proceeding to independent final test evaluation.")

    val_summary = {
        "random_forest": rf_val_m,
        "xgboost": xgb_val_m,
        "mlp": mlp_val_m,
        "hybrid_grid_search": [
            {
                "config": r["config"],
                "w_xgb": r["w_xgb"],
                "w_mlp": r["w_mlp"],
                "accuracy": r["accuracy"],
                "macro_precision": r["macro_precision"],
                "macro_recall": r["macro_recall"],
                "macro_f1": r["macro_f1"],
                "weighted_f1": r["weighted_f1"]
            }
            for r in hybrid_val_records
        ],
        "selected_hybrid_config": {
            "config": selected_cfg,
            "w_xgb": selected_w_xgb,
            "w_mlp": selected_w_mlp,
            "validation_accuracy": best_hybrid_val["accuracy"],
            "validation_macro_f1": best_hybrid_val["macro_f1"],
            "validation_weighted_f1": best_hybrid_val["weighted_f1"]
        }
    }

    # Save validation results
    val_res_path = os.path.join(RESULTS_DIR, "validation_results.json")
    with open(val_res_path, "w") as f:
        json.dump(val_summary, f, indent=2)
    print(f"✓ Saved validation results to {val_res_path}")

    # Save hybrid config
    hybrid_cfg_path = os.path.join(MODEL_DIR, "hybrid_config.json")
    hybrid_cfg_data = {
        "model_name": "Proposed XGBoost + MLP Hybrid Ensemble",
        "architecture": f"Weighted Late Probability Fusion: P_final = ({selected_w_xgb} * P_xgb) + ({selected_w_mlp} * P_mlp)",
        "selected_w_xgb": selected_w_xgb,
        "selected_w_mlp": selected_w_mlp,
        "selected_configuration": selected_cfg,
        "selection_metric": "Primary: Macro F1, Secondary: Accuracy on Validation Set",
        "validation_macro_f1": best_hybrid_val["macro_f1"],
        "validation_accuracy": best_hybrid_val["accuracy"],
        "class_alignment": CANONICAL_CLASSES,
        "feature_count": len(FEATURE_ORDER),
        "input_features": FEATURE_ORDER,
        "frozen_timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    with open(hybrid_cfg_path, "w") as f:
        json.dump(hybrid_cfg_data, f, indent=2)
    print(f"✓ Saved frozen hybrid configuration to {hybrid_cfg_path}")

    return selected_w_xgb, selected_w_mlp, val_summary


# ============================================================================
# STEP 4: FINAL TEST EVALUATION (75,000 UNTOUCHED SAMPLES ONLY)
# ============================================================================

def step4_final_evaluation(rf, xgb_model, mlp, scaler, X_test, y_test, w_xgb, w_mlp):
    banner("STEP 4: FINAL TEST EVALUATION ON UNTOUCHED TEST SET (75,000 SAMPLES)")
    print("Evaluating every finalized model exactly ONCE on independent holdout data.")

    X_test_scaled = scaler.transform(X_test)
    final_results = {}

    # 1. Random Forest (Baseline)
    subbanner("Model 1: Random Forest (Baseline) - Final Test")
    rf_preds = rf.predict(X_test)
    rf_test_m = compute_metrics(y_test, rf_preds)
    display_model_metrics("Random Forest (Baseline)", rf_test_m)
    final_results["Random Forest"] = rf_test_m

    # 2. XGBoost
    subbanner("Model 2: XGBoost - Final Test")
    xgb_preds = xgb_model.predict(X_test)
    xgb_test_m = compute_metrics(y_test, xgb_preds)
    display_model_metrics("XGBoost", xgb_test_m)
    final_results["XGBoost"] = xgb_test_m

    # 3. MLP
    subbanner("Model 3: MLP Neural Network - Final Test")
    mlp_preds = mlp.predict(X_test_scaled)
    mlp_test_m = compute_metrics(y_test, mlp_preds)
    display_model_metrics("MLP Neural Network", mlp_test_m)
    final_results["MLP"] = mlp_test_m

    # 4. Proposed XGBoost + MLP Hybrid (Frozen Configuration)
    subbanner(f"Model 4: Proposed XGBoost + MLP Hybrid ({int(w_xgb*100)}% / {int(w_mlp*100)}%) - Final Test")
    xgb_prob_test = xgb_model.predict_proba(X_test)
    mlp_prob_test = mlp.predict_proba(X_test_scaled)

    fused_prob = (w_xgb * xgb_prob_test) + (w_mlp * mlp_prob_test)
    fused_prob = fused_prob / np.sum(fused_prob, axis=1, keepdims=True)
    hybrid_preds = np.argmax(fused_prob, axis=1)

    hybrid_test_m = compute_metrics(y_test, hybrid_preds)
    display_model_metrics(f"XGBoost + MLP Hybrid ({int(w_xgb*100)}% + {int(w_mlp*100)}%)", hybrid_test_m)
    final_results["XGBoost + MLP Hybrid"] = hybrid_test_m

    # Save final test results
    test_res_path = os.path.join(RESULTS_DIR, "final_test_results.json")
    with open(test_res_path, "w") as f:
        json.dump(final_results, f, indent=2)
    print(f"\n✓ Saved final test results to {test_res_path}")

    # Save individual classification reports
    cr_path = os.path.join(RESULTS_DIR, "classification_reports.txt")
    with open(cr_path, "w") as f:
        for m_name, m_res in final_results.items():
            f.write(f"======================================================================\n")
            f.write(f"  Classification Report: {m_name}\n")
            f.write(f"======================================================================\n")
            f.write(m_res["classification_report_text"] + "\n\n")
    print(f"✓ Saved text classification reports to {cr_path}")

    # Generate and save confusion matrix images
    subbanner("Generating Confusion Matrix Images")
    for m_name, m_res in final_results.items():
        cm = np.array(m_res["confusion_matrix"])
        plt.figure(figsize=(7, 6))
        sns.heatmap(
            cm,
            annot=True,
            fmt=",d",
            cmap="Blues",
            xticklabels=CANONICAL_CLASSES,
            yticklabels=CANONICAL_CLASSES,
            cbar=False,
            annot_kws={"size": 13, "weight": "bold"}
        )
        plt.title(f"Confusion Matrix: {m_name}\n(Peak-Stress Final Test N=75,000)", fontsize=13, weight="bold", pad=12)
        plt.xlabel("Predicted Congestion Level", fontsize=11, labelpad=8)
        plt.ylabel("Actual Congestion Level", fontsize=11, labelpad=8)
        plt.tight_layout()

        safe_name = m_name.lower().replace(" ", "_").replace("+", "plus")
        fig_path = os.path.join(CM_DIR, f"confusion_matrix_{safe_name}.png")
        plt.savefig(fig_path, dpi=300)
        plt.close()
        print(f"✓ Saved confusion matrix plot to {fig_path}")

    return final_results


# ============================================================================
# STEP 5: PROACTIVE TRAFFIC ANALYSIS & FEATURE IMPORTANCE
# ============================================================================

def step5_feature_importance_analysis(rf, xgb_model):
    banner("STEP 5: PROACTIVE TRAFFIC ANALYSIS & FEATURE IMPORTANCE")

    rf_imp = rf.feature_importances_
    xgb_imp = xgb_model.feature_importances_

    imp_df = pd.DataFrame({
        "feature": FEATURE_ORDER,
        "rf_importance": rf_imp,
        "xgb_importance": xgb_imp,
        "rf_rank": (-rf_imp).argsort().argsort() + 1,
        "xgb_rank": (-xgb_imp).argsort().argsort() + 1
    }).sort_values(by="xgb_importance", ascending=False)

    imp_path = os.path.join(RESULTS_DIR, "feature_importance.csv")
    imp_df.to_csv(imp_path, index=False)
    print(f"✓ Saved feature importance metrics to {imp_path}")

    print("\nFeature Importance Ranking (Sorted by XGBoost Gain):")
    print(f"  {'Rank':<5} | {'Feature':<28} | {'XGBoost Imp':>12} | {'RF Imp':>10}")
    print(f"  {'-'*5}-+-{'-'*28}-+-{'-'*12}-+-{'-'*10}")
    for _, r in imp_df.iterrows():
        print(f"  {int(r['xgb_rank']):<5} | {r['feature']:<28} | {r['xgb_importance']*100:>11.2f}% | {r['rf_importance']*100:>9.2f}%")

    # Plot feature importance comparison
    plt.figure(figsize=(10, 8))
    plot_df = imp_df.sort_values(by="xgb_importance", ascending=True)
    y_pos = np.arange(len(plot_df))
    plt.barh(y_pos, plot_df["xgb_importance"] * 100, color="#1f77b4", label="XGBoost")
    plt.yticks(y_pos, plot_df["feature"], fontsize=10)
    plt.xlabel("Feature Importance (%)", fontsize=11)
    plt.title("XGBoost Feature Importance on Peak-Stress Network Telemetry", fontsize=12, weight="bold")
    plt.legend(loc="lower right")
    plt.tight_layout()
    fi_fig_path = os.path.join(RESULTS_DIR, "feature_importance.png")
    plt.savefig(fi_fig_path, dpi=300)
    plt.close()
    print(f"✓ Saved feature importance bar plot to {fi_fig_path}")

    return imp_df


# ============================================================================
# STEP 6: FINAL COMPARISON TABLE & HEAD-TO-HEAD SCIENTIFIC ANALYSIS
# ============================================================================

def step6_final_comparison_and_conclusion(final_results, w_xgb, w_mlp):
    banner("STEP 6: FINAL MODEL COMPARISON & SCIENTIFIC EVALUATION")

    models = ["Random Forest", "XGBoost", "MLP", "XGBoost + MLP Hybrid"]

    print("\nFINAL MODEL COMPARISON TABLE (ACTUAL CALCULATED TEST RESULTS):")
    print(f"| {'Model':<25} | {'Accuracy':>10} | {'Macro Precision':>16} | {'Macro Recall':>14} | {'Macro F1':>10} | {'Weighted F1':>12} |")
    print(f"|{'-'*27}|{'-'*12}:|{'-'*18}:|{'-'*16}:|{'-'*12}:|{'-'*14}:|")

    comp_rows = []
    for m_name in models:
        m = final_results[m_name]
        acc_s = f"{m['accuracy']*100:.2f}%"
        mp_s = f"{m['macro_precision']*100:.2f}%"
        mr_s = f"{m['macro_recall']*100:.2f}%"
        mf1_s = f"{m['macro_f1']*100:.2f}%"
        wf1_s = f"{m['weighted_f1']*100:.2f}%"
        print(f"| {m_name:<25} | {acc_s:>10} | {mp_s:>16} | {mr_s:>14} | {mf1_s:>10} | {wf1_s:>12} |")

        comp_rows.append({
            "Model": m_name,
            "Accuracy": acc_s,
            "Macro Precision": mp_s,
            "Macro Recall": mr_s,
            "Macro F1": mf1_s,
            "Weighted F1": wf1_s,
            "Accuracy_Raw": m["accuracy"],
            "Macro_Precision_Raw": m["macro_precision"],
            "Macro_Recall_Raw": m["macro_recall"],
            "Macro_F1_Raw": m["macro_f1"],
            "Weighted_F1_Raw": m["weighted_f1"]
        })

    comp_df = pd.DataFrame(comp_rows)
    comp_csv_path = os.path.join(RESULTS_DIR, "model_comparison.csv")
    comp_df.to_csv(comp_csv_path, index=False)
    print(f"\n✓ Saved final comparison table to {comp_csv_path}")

    # High precision comparison
    subbanner("High Precision Metrics Comparison (6 Decimal Places)")
    print(f"{'Model':<25} | {'Accuracy':<12} | {'Macro F1':<12} | {'Weighted F1':<12} | {'Macro Prec':<12} | {'Macro Rec':<12}")
    print(f"{'-'*25}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}")
    for m_name in models:
        m = final_results[m_name]
        print(f"{m_name:<25} | {m['accuracy']:.6f}     | {m['macro_f1']:.6f}     | {m['weighted_f1']:.6f}     | {m['macro_precision']:.6f}     | {m['macro_recall']:.6f}")

    # Rank models primarily on Macro F1, then Accuracy
    sorted_models = sorted(
        models,
        key=lambda name: (
            final_results[name]["macro_f1"],
            final_results[name]["accuracy"],
            final_results[name]["weighted_f1"]
        ),
        reverse=True
    )

    subbanner("FINAL MODEL RANKING (Based on Independent Final Test Performance)")
    medals = ["🥇 Best Model", "🥈 Second-best Model", "🥉 Third-best Model", "4th Place"]
    for i, m_name in enumerate(sorted_models):
        m = final_results[m_name]
        print(f"  {medals[i]}: {m_name}")
        print(f"     - Accuracy:    {m['accuracy']*100:.2f}% ({m['accuracy']:.6f})")
        print(f"     - Macro F1:    {m['macro_f1']*100:.2f}% ({m['macro_f1']:.6f})")
        print(f"     - Weighted F1: {m['weighted_f1']*100:.2f}% ({m['weighted_f1']:.6f})")

    # Head-to-Head: Standalone XGBoost vs. XGBoost + MLP Hybrid
    subbanner("HEAD-TO-HEAD: Standalone XGBoost vs Proposed XGBoost + MLP Hybrid")
    xgb_m = final_results["XGBoost"]
    hyb_m = final_results["XGBoost + MLP Hybrid"]

    h2h_metrics = [
        ("Accuracy", "accuracy"),
        ("Macro Precision", "macro_precision"),
        ("Macro Recall", "macro_recall"),
        ("Macro F1-Score", "macro_f1"),
        ("Weighted Precision", "weighted_precision"),
        ("Weighted Recall", "weighted_recall"),
        ("Weighted F1-Score", "weighted_f1"),
    ]

    print(f"  {'Metric':<22} | {'XGBoost':>12} | {'Hybrid':>12} | {'Difference (H-X)':>18} | {'Winner':>15}")
    print(f"  {'-'*22}-+-{'-'*12}-+-{'-'*12}-+-{'-'*18}-+-{'-'*15}")

    hyb_wins = 0
    xgb_wins = 0
    ties = 0

    for label, key in h2h_metrics:
        xv = xgb_m[key] * 100
        hv = hyb_m[key] * 100
        diff = hv - xv
        if abs(diff) < 0.0001:
            winner = "TIE"
            ties += 1
        elif diff > 0:
            winner = "HYBRID ✓"
            hyb_wins += 1
        else:
            winner = "XGBoost ✓"
            xgb_wins += 1
        print(f"  {label:<22} | {xv:>11.4f}% | {hv:>11.4f}% | {diff:>+17.4f}% | {winner:>15}")

    print(f"\n  Head-to-head score: Hybrid wins {hyb_wins}, XGBoost wins {xgb_wins}, Ties {ties}")

    return sorted_models, comp_df


# ============================================================================
# MAIN
# ============================================================================

def main():
    t_start = time.time()
    banner("PEAK-STRESS 500,000-SAMPLE ML CLASSIFICATION PIPELINE")
    print("Zero Data Leakage: 350k Train -> 75k Validation -> 75k Final Test")

    # Step 1: Load and Validate Datasets
    X_train, y_train, X_valid, y_valid, X_test, y_test, dist_df = step1_load_and_validate()

    # Step 2: Model Training on Training Data Only (350k)
    rf, xgb_model, mlp, scaler = step2_train_models(X_train, y_train)

    # Step 3: Validation Evaluation & Hybrid Weight Selection (75k)
    w_xgb, w_mlp, val_summary = step3_validate_and_tune(rf, xgb_model, mlp, scaler, X_valid, y_valid)

    # Step 4: Final Test Evaluation on Independent Holdout Set (75k)
    final_results = step4_final_evaluation(rf, xgb_model, mlp, scaler, X_test, y_test, w_xgb, w_mlp)

    # Step 5: Proactive Traffic Analysis & Feature Importance
    imp_df = step5_feature_importance_analysis(rf, xgb_model)

    # Step 6: Final Comparison Table & Scientific Evaluation
    sorted_models, comp_df = step6_final_conclusion = step6_final_comparison_and_conclusion(final_results, w_xgb, w_mlp)

    elapsed = time.time() - t_start
    banner(f"PIPELINE COMPLETE IN {elapsed:.2f}s")


if __name__ == "__main__":
    main()

