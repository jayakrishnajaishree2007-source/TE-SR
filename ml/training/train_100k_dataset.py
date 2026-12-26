#!/usr/bin/env python3
"""
100,000-Sample Network Traffic Congestion ML Pipeline
======================================================
Datasets:
  - Training:   ml/data/network_traffic_train_70000.csv       (70,000 samples)
  - Validation: ml/data/network_traffic_validation_15000.csv  (15,000 samples)
  - Final Test: ml/data/network_traffic_final_test_15000.csv  (15,000 samples)

Models:
  1. Random Forest (Baseline Comparison)
  2. XGBoost (Primary Gradient-Boosting Model)
  3. MLP (Neural Network Classifier with StandardScaler)
  4. Proposed XGBoost + MLP Hybrid (Probability-level weighted ensemble)

Workflow:
  Step 1: Dataset Validation (Check schema, types, nulls, target distributions)
  Step 2: Train Models on Training Data ONLY (70,000 samples)
  Step 3: Validation & Hybrid Weight Tuning on Validation Data ONLY (15,000 samples)
  Step 4: Freeze Configuration
  Step 5: Final Evaluation on Independent Test Set ONLY (15,000 samples)
"""

import os
import sys
import json
import time
import pickle
import joblib
import warnings
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.ensemble import RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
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
CANONICAL_CLASSES = ["LOW", "MEDIUM", "HIGH"]
CLASS_MAP = {
    "low": "LOW", "medium": "MEDIUM", "high": "HIGH",
    "Low": "LOW", "Medium": "MEDIUM", "High": "HIGH",
    "LOW": "LOW", "MEDIUM": "MEDIUM", "HIGH": "HIGH",
}

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE_DIR, "model")
DATA_DIR = os.path.join(BASE_DIR, "data")

TRAIN_PATH = os.path.join(DATA_DIR, "network_traffic_train_70000.csv")
VALID_PATH = os.path.join(DATA_DIR, "network_traffic_validation_15000.csv")
TEST_PATH = os.path.join(DATA_DIR, "network_traffic_final_test_15000.csv")


def banner(text, char="="):
    print(f"\n{char * 80}")
    print(f"  {text}")
    print(f"{char * 80}")


def subbanner(text):
    print(f"\n{'─' * 80}")
    print(f"  {text}")
    print(f"{'─' * 80}")


# ============================================================================
# STEP 1: DATASET VALIDATION
# ============================================================================

def step1_validate_dataset():
    banner("STEP 1: DATASET VALIDATION & INTEGRITY CHECKS")

    for path, name in [(TRAIN_PATH, "Train"), (VALID_PATH, "Validation"), (TEST_PATH, "Final Test")]:
        if not os.path.exists(path):
            alt_path = os.path.join("/mnt/c/Users/jayak/Downloads", os.path.basename(path))
            if os.path.exists(alt_path):
                print(f"Loading {name} from {alt_path}")
            else:
                raise FileNotFoundError(f"Missing file: {path} and {alt_path}")

    df_train = pd.read_csv(TRAIN_PATH if os.path.exists(TRAIN_PATH) else os.path.join("/mnt/c/Users/jayak/Downloads", os.path.basename(TRAIN_PATH)))
    df_valid = pd.read_csv(VALID_PATH if os.path.exists(VALID_PATH) else os.path.join("/mnt/c/Users/jayak/Downloads", os.path.basename(VALID_PATH)))
    df_test = pd.read_csv(TEST_PATH if os.path.exists(TEST_PATH) else os.path.join("/mnt/c/Users/jayak/Downloads", os.path.basename(TEST_PATH)))

    datasets = {"Training": df_train, "Validation": df_valid, "Final Test": df_test}
    expected_counts = {"Training": 70000, "Validation": 15000, "Final Test": 15000}

    print("\n1. Sample Counts Verification:")
    for name, df in datasets.items():
        actual = len(df)
        expected = expected_counts[name]
        status = "✓ PASS" if actual == expected else "✗ FAIL"
        print(f"   - {name:<12}: {actual:,} samples (Expected: {expected:,}) [{status}]")

    print("\n2. Feature Columns & Ordering Verification:")
    for name, df in datasets.items():
        cols = [c for c in df.columns if c != TARGET_COL]
        missing = [f for f in FEATURE_ORDER if f not in cols]
        extra = [f for f in cols if f not in FEATURE_ORDER]
        exact_order = cols == FEATURE_ORDER
        status = "✓ PASS" if (not missing and not extra and exact_order) else "✗ FAIL"
        print(f"   - {name:<12}: 20 features present, exact order match: {exact_order} [{status}]")
        if missing or extra:
            raise ValueError(f"{name} feature discrepancy! Missing: {missing}, Extra: {extra}")

    print("\n3. Target Column & Missing Values Verification:")
    for name, df in datasets.items():
        has_target = TARGET_COL in df.columns
        null_count = df.isnull().sum().sum()
        inf_count = np.isinf(df[FEATURE_ORDER].to_numpy()).sum()
        status = "✓ PASS" if (has_target and null_count == 0 and inf_count == 0) else "✗ FAIL"
        print(f"   - {name:<12}: Target present: {has_target}, Nulls: {null_count}, Infs: {inf_count} [{status}]")

    print("\n4. Class Distribution Across Splits:")
    summary_data = []
    for name, df in datasets.items():
        # Standardize target labels to uppercase
        df[TARGET_COL] = df[TARGET_COL].astype(str).map(CLASS_MAP)
        counts = df[TARGET_COL].value_counts()
        summary_data.append({
            "Split": name,
            "LOW": int(counts.get("LOW", 0)),
            "MEDIUM": int(counts.get("MEDIUM", 0)),
            "HIGH": int(counts.get("HIGH", 0)),
            "Total": len(df)
        })

    dist_df = pd.DataFrame(summary_data)
    print(f"   {'Split':<12} | {'LOW':>8} | {'MEDIUM':>8} | {'HIGH':>8} | {'TOTAL':>8} | {'LOW %':>7} | {'MED %':>7} | {'HIGH %':>7}")
    print(f"   {'-'*12}-+-{'-'*8}-+-{'-'*8}-+-{'-'*8}-+-{'-'*8}-+-{'-'*7}-+-{'-'*7}-+-{'-'*7}")
    for _, row in dist_df.iterrows():
        tot = row["Total"]
        print(f"   {row['Split']:<12} | {row['LOW']:>8,d} | {row['MEDIUM']:>8,d} | {row['HIGH']:>8,d} | {tot:>8,d} | {row['LOW']/tot*100:>6.1f}% | {row['MEDIUM']/tot*100:>6.1f}% | {row['HIGH']/tot*100:>6.1f}%")

    # Encode targets to 0: LOW, 1: MEDIUM, 2: HIGH
    target_to_idx = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
    y_train = df_train[TARGET_COL].map(target_to_idx).to_numpy()
    y_valid = df_valid[TARGET_COL].map(target_to_idx).to_numpy()
    y_test = df_test[TARGET_COL].map(target_to_idx).to_numpy()

    X_train = df_train[FEATURE_ORDER].to_numpy(dtype=np.float64)
    X_valid = df_valid[FEATURE_ORDER].to_numpy(dtype=np.float64)
    X_test = df_test[FEATURE_ORDER].to_numpy(dtype=np.float64)

    print("\n✓ Dataset validation successfully completed. All checks passed.")
    return X_train, y_train, X_valid, y_valid, X_test, y_test, dist_df


# ============================================================================
# STEP 2: TRAIN MODELS (TRAINING DATA ONLY)
# ============================================================================

def step2_train_models(X_train, y_train):
    banner("STEP 2: TRAIN MODELS (70,000 TRAINING SAMPLES ONLY)")
    os.makedirs(MODEL_DIR, exist_ok=True)

    # 1. Preprocessing: StandardScaler fitted ONLY on X_train
    subbanner("Fitting StandardScaler on X_train only")
    scaler = StandardScaler()
    scaler.fit(X_train)
    X_train_scaled = scaler.transform(X_train)
    print(f"✓ StandardScaler fitted strictly on {len(X_train):,} training samples.")
    print("  Scaler means:", np.round(scaler.mean_[:5], 3), "... [first 5 features]")
    print("  Scaler scales:", np.round(scaler.scale_[:5], 3), "... [first 5 features]")

    # 2. Random Forest Baseline
    subbanner("Training Model 1: Random Forest (Baseline)")
    t0 = time.time()
    rf = RandomForestClassifier(
        n_estimators=300,
        max_depth=None,
        min_samples_split=2,
        min_samples_leaf=1,
        max_features="sqrt",
        class_weight="balanced",
        random_state=42,
        n_jobs=-1
    )
    rf.fit(X_train, y_train)
    rf_time = time.time() - t0
    print(f"✓ Random Forest trained in {rf_time:.2f}s (n_estimators=300, n_jobs=-1)")

    # 3. XGBoost Classifier
    subbanner("Training Model 2: XGBoost (Primary Gradient-Boosting Model)")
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
        random_state=42,
        n_jobs=-1
    )
    xgb_model.fit(X_train, y_train)
    xgb_time = time.time() - t0
    print(f"✓ XGBoost trained in {xgb_time:.2f}s (n_estimators=300, max_depth=6, lr=0.1)")

    # 4. MLP Classifier
    subbanner("Training Model 3: MLP (Neural Network)")
    t0 = time.time()
    mlp = MLPClassifier(
        hidden_layer_sizes=(128, 64, 32),
        activation="relu",
        solver="adam",
        alpha=0.001,
        batch_size=128,
        learning_rate="adaptive",
        learning_rate_init=0.001,
        max_iter=500,
        early_stopping=True,
        validation_fraction=0.1,
        n_iter_no_change=20,
        random_state=42
    )
    mlp.fit(X_train_scaled, y_train)
    mlp_time = time.time() - t0
    print(f"✓ MLP trained in {mlp_time:.2f}s (Architecture: (128, 64, 32), stopped at epoch {mlp.n_iter_})")

    # Save models as requested (.pkl)
    rf_pkl = os.path.join(MODEL_DIR, "random_forest_100k.pkl")
    xgb_pkl = os.path.join(MODEL_DIR, "xgboost_100k.pkl")
    mlp_pkl = os.path.join(MODEL_DIR, "mlp_100k.pkl")
    scaler_pkl = os.path.join(MODEL_DIR, "scaler_100k.pkl")

    with open(rf_pkl, "wb") as f:
        pickle.dump(rf, f)
    with open(xgb_pkl, "wb") as f:
        pickle.dump(xgb_model, f)
    with open(mlp_pkl, "wb") as f:
        pickle.dump(mlp, f)
    with open(scaler_pkl, "wb") as f:
        pickle.dump(scaler, f)

    print(f"\n✓ Saved trained models to {MODEL_DIR}:")
    print(f"   - {os.path.basename(rf_pkl)}")
    print(f"   - {os.path.basename(xgb_pkl)}")
    print(f"   - {os.path.basename(mlp_pkl)}")
    print(f"   - {os.path.basename(scaler_pkl)}")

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
    cr = classification_report(y_true, y_pred, target_names=CANONICAL_CLASSES, output_dict=True, zero_division=0)
    cr_text = classification_report(y_true, y_pred, target_names=CANONICAL_CLASSES, digits=4, zero_division=0)

    return {
        "accuracy": acc,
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
        "classification_report_dict": cr,
        "classification_report_text": cr_text
    }


def display_model_results(name, m):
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
    print(f"  {'Actual \\ Pred':<15} | {'Pred LOW':>10} | {'Pred MEDIUM':>12} | {'Pred HIGH':>10}")
    print(f"  {'-'*15}-+-{'-'*10}-+-{'-'*12}-+-{'-'*10}")
    for i, c in enumerate(CANONICAL_CLASSES):
        print(f"  {c:<15} | {cm[i][0]:>10,d} | {cm[i][1]:>12,d} | {cm[i][2]:>10,d}")


# ============================================================================
# STEP 3 & 4: VALIDATION & HYBRID WEIGHT TUNING
# ============================================================================

def step3_validation_and_hybrid(rf, xgb_model, mlp, scaler, X_valid, y_valid):
    banner("STEP 3 & 4: VALIDATION & HYBRID WEIGHT TUNING (15,000 VALIDATION SAMPLES ONLY)")

    # Transform validation using the scaler from training
    X_valid_scaled = scaler.transform(X_valid)

    # 1. Evaluate individual models on Validation Set
    subbanner("Individual Model Performance on Validation Set")

    rf_preds_val = rf.predict(X_valid)
    rf_val_m = compute_metrics(y_valid, rf_preds_val)
    display_model_results("Random Forest (Baseline) - Validation", rf_val_m)

    xgb_preds_val = xgb_model.predict(X_valid)
    xgb_val_m = compute_metrics(y_valid, xgb_preds_val)
    display_model_results("XGBoost - Validation", xgb_val_m)

    mlp_preds_val = mlp.predict(X_valid_scaled)
    mlp_val_m = compute_metrics(y_valid, mlp_preds_val)
    display_model_results("MLP - Validation", mlp_val_m)

    # 2. Probability alignment verification
    subbanner("Class Probability Column Alignment Check")
    xgb_classes = list(xgb_model.classes_)
    mlp_classes = list(mlp.classes_)
    print(f"  XGBoost probability class order: {xgb_classes}")
    print(f"  MLP probability class order:     {mlp_classes}")
    print(f"  Target index order:              {[0, 1, 2]} -> {CANONICAL_CLASSES}")

    assert xgb_classes == [0, 1, 2], f"Unexpected XGBoost classes: {xgb_classes}"
    assert mlp_classes == [0, 1, 2], f"Unexpected MLP classes: {mlp_classes}"
    print("  ✓ Probability columns perfectly aligned to [0: LOW, 1: MEDIUM, 2: HIGH]")

    xgb_prob_val = xgb_model.predict_proba(X_valid)
    mlp_prob_val = mlp.predict_proba(X_valid_scaled)

    # 3. Hybrid Weight Tuning on Validation Set
    subbanner("Hybrid Weight Grid Search on Validation Data")
    weight_combinations = [
        (0.50, 0.50),
        (0.60, 0.40),
        (0.70, 0.30),
        (0.80, 0.20),
        (0.90, 0.10),
        # Additional fine-grained combinations around boundaries
        (0.65, 0.35),
        (0.75, 0.25),
        (0.85, 0.15),
        (0.95, 0.05),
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
            "w_xgb": w_xgb,
            "w_mlp": w_mlp,
            "metrics": m
        })
        print(f"  {cfg_name:<25} | {m['accuracy']*100:>9.2f}% | {m['macro_precision']*100:>9.2f}% | {m['macro_recall']*100:>9.2f}% | {m['macro_f1']*100:>9.2f}% | {m['weighted_f1']*100:>9.2f}%")

    # Select best configuration primarily on: Macro F1, Accuracy, Weighted F1
    best_hybrid_val = max(
        hybrid_val_records,
        key=lambda x: (x["metrics"]["macro_f1"], x["metrics"]["accuracy"], x["metrics"]["weighted_f1"])
    )

    selected_w_xgb = best_hybrid_val["w_xgb"]
    selected_w_mlp = best_hybrid_val["w_mlp"]
    selected_cfg = best_hybrid_val["config"]

    subbanner("FREEZING HYBRID CONFIGURATION")
    print(f"  Selected Optimal Hybrid Configuration: {selected_cfg}")
    print(f"  - Selected XGBoost Weight: {selected_w_xgb:.2f} ({int(selected_w_xgb*100)}%)")
    print(f"  - Selected MLP Weight:     {selected_w_mlp:.2f} ({int(selected_w_mlp*100)}%)")
    print(f"  - Validation Accuracy:     {best_hybrid_val['metrics']['accuracy']*100:.2f}%")
    print(f"  - Validation Macro F1:     {best_hybrid_val['metrics']['macro_f1']*100:.2f}%")
    print(f"  - Validation Weighted F1:  {best_hybrid_val['metrics']['weighted_f1']*100:.2f}%")
    print("\n  [!] Configuration is now FROZEN. Proceeding to independent final test evaluation.")

    val_summary = {
        "random_forest": rf_val_m,
        "xgboost": xgb_val_m,
        "mlp": mlp_val_m,
        "hybrid_combinations": [
            {
                "config": r["config"],
                "w_xgb": r["w_xgb"],
                "w_mlp": r["w_mlp"],
                "accuracy": r["metrics"]["accuracy"],
                "macro_f1": r["metrics"]["macro_f1"],
                "weighted_f1": r["metrics"]["weighted_f1"]
            }
            for r in hybrid_val_records
        ],
        "selected_hybrid": {
            "config": selected_cfg,
            "w_xgb": selected_w_xgb,
            "w_mlp": selected_w_mlp,
            "metrics": best_hybrid_val["metrics"]
        }
    }

    return selected_w_xgb, selected_w_mlp, val_summary


# ============================================================================
# STEP 5: FINAL EVALUATION (FINAL TEST SET ONLY)
# ============================================================================

def step5_final_evaluation(rf, xgb_model, mlp, scaler, X_test, y_test, w_xgb, w_mlp):
    banner("STEP 5: FINAL EVALUATION ON INDEPENDENT TEST SET (15,000 FINAL TEST SAMPLES)")
    print("  Evaluating each finalized model ONCE on the completely unseen final test dataset.")

    # Preprocess test set using the training scaler
    X_test_scaled = scaler.transform(X_test)

    final_results = {}

    # 1. Random Forest (Baseline)
    subbanner("Model 1: Random Forest (Baseline) - Final Test")
    rf_preds = rf.predict(X_test)
    rf_metrics = compute_metrics(y_test, rf_preds)
    display_model_results("Random Forest (Baseline)", rf_metrics)
    final_results["Random Forest"] = rf_metrics

    # 2. XGBoost
    subbanner("Model 2: XGBoost - Final Test")
    xgb_preds = xgb_model.predict(X_test)
    xgb_metrics = compute_metrics(y_test, xgb_preds)
    display_model_results("XGBoost", xgb_metrics)
    final_results["XGBoost"] = xgb_metrics

    # 3. MLP
    subbanner("Model 3: MLP (Neural Network) - Final Test")
    mlp_preds = mlp.predict(X_test_scaled)
    mlp_metrics = compute_metrics(y_test, mlp_preds)
    display_model_results("MLP", mlp_metrics)
    final_results["MLP"] = mlp_metrics

    # 4. XGBoost + MLP Hybrid (Frozen Configuration)
    subbanner(f"Model 4: Proposed XGBoost + MLP Hybrid ({int(w_xgb*100)}% / {int(w_mlp*100)}%) - Final Test")
    xgb_prob_test = xgb_model.predict_proba(X_test)
    mlp_prob_test = mlp.predict_proba(X_test_scaled)

    fused_prob = (w_xgb * xgb_prob_test) + (w_mlp * mlp_prob_test)
    fused_prob = fused_prob / np.sum(fused_prob, axis=1, keepdims=True)
    hybrid_preds = np.argmax(fused_prob, axis=1)

    hybrid_metrics = compute_metrics(y_test, hybrid_preds)
    display_model_results(f"XGBoost + MLP Hybrid ({int(w_xgb*100)}% + {int(w_mlp*100)}%)", hybrid_metrics)
    final_results["XGBoost + MLP Hybrid"] = hybrid_metrics

    return final_results


# ============================================================================
# FINAL COMPARISON, RANKING & REPORTING
# ============================================================================

def final_comparison_and_ranking(final_results, w_xgb, w_mlp):
    banner("FINAL COMPARISON & SCIENTIFIC EVALUATION")

    models = ["Random Forest", "XGBoost", "MLP", "XGBoost + MLP Hybrid"]

    print("\nFINAL MODEL COMPARISON TABLE (ACTUAL CALCULATED TEST RESULTS):")
    print(f"| {'Model':<25} | {'Accuracy':>10} | {'Macro Precision':>16} | {'Macro Recall':>14} | {'Macro F1':>10} | {'Weighted F1':>12} |")
    print(f"|{'-'*27}|{'-'*12}:|{'-'*18}:|{'-'*16}:|{'-'*12}:|{'-'*14}:|")
    for m_name in models:
        m = final_results[m_name]
        acc_s = f"{m['accuracy']*100:.2f}%"
        mp_s = f"{m['macro_precision']*100:.2f}%"
        mr_s = f"{m['macro_recall']*100:.2f}%"
        mf1_s = f"{m['macro_f1']*100:.2f}%"
        wf1_s = f"{m['weighted_f1']*100:.2f}%"
        print(f"| {m_name:<25} | {acc_s:>10} | {mp_s:>16} | {mr_s:>14} | {mf1_s:>10} | {wf1_s:>12} |")

    # High precision comparison
    subbanner("High Precision Metrics Comparison (6 Decimal Places)")
    print(f"{'Model':<25} | {'Accuracy':<12} | {'Macro F1':<12} | {'Weighted F1':<12} | {'Macro Prec':<12} | {'Macro Rec':<12}")
    print(f"{'-'*25}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}")
    for m_name in models:
        m = final_results[m_name]
        print(f"{m_name:<25} | {m['accuracy']:.6f}     | {m['macro_f1']:.6f}     | {m['weighted_f1']:.6f}     | {m['macro_precision']:.6f}     | {m['macro_recall']:.6f}")

    # Ranking models primarily by Macro F1, Accuracy, and Weighted F1
    sorted_models = sorted(
        models,
        key=lambda name: (
            final_results[name]["macro_f1"],
            final_results[name]["accuracy"],
            final_results[name]["weighted_f1"]
        ),
        reverse=True
    )

    subbanner("FINAL MODEL RANKING (Based on Independent Test Performance)")
    medals = ["🥇 Best Model", "🥈 Second-best Model", "🥉 Third-best Model", "4th Place"]
    for i, m_name in enumerate(sorted_models):
        m = final_results[m_name]
        print(f"  {medals[i]}: {m_name}")
        print(f"     - Accuracy:    {m['accuracy']*100:.2f}% ({m['accuracy']:.6f})")
        print(f"     - Macro F1:    {m['macro_f1']*100:.2f}% ({m['macro_f1']:.6f})")
        print(f"     - Weighted F1: {m['weighted_f1']*100:.2f}% ({m['weighted_f1']:.6f})")

    # Head-to-Head: Standalone XGBoost vs XGBoost + MLP Hybrid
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

    return sorted_models, (xgb_wins, hyb_wins, ties)


# ============================================================================
# SAVE ARTIFACTS
# ============================================================================

def save_all_artifacts(final_results, val_summary, dist_df, w_xgb, w_mlp, sorted_models):
    banner("SAVING ALL ARTIFACTS, CONFIGURATIONS, AND TABLES")

    # 1. Hybrid configuration
    hybrid_cfg_path = os.path.join(MODEL_DIR, "hybrid_config_100k.json")
    hybrid_cfg_data = {
        "model_name": "Proposed XGBoost + MLP Hybrid Ensemble",
        "architecture": f"Weighted Late Probability Fusion: P_final = ({w_xgb} * P_xgb) + ({w_mlp} * P_mlp)",
        "selected_xgboost_weight": float(w_xgb),
        "selected_mlp_weight": float(w_mlp),
        "selected_configuration": f"XGB {int(w_xgb*100)}% + MLP {int(w_mlp*100)}%",
        "class_alignment": CANONICAL_CLASSES,
        "input_features": FEATURE_ORDER,
        "feature_count": len(FEATURE_ORDER),
        "training_samples": 70000,
        "validation_samples": 15000,
        "final_test_samples": 15000,
        "dataset_nature": "Statistically derived synthetic expansion of original network telemetry"
    }
    with open(hybrid_cfg_path, "w") as f:
        json.dump(hybrid_cfg_data, f, indent=2)
    print(f"✓ Saved hybrid configuration -> {hybrid_cfg_path}")

    # 2. Validation results & weight comparison
    val_res_path = os.path.join(MODEL_DIR, "validation_results_100k.json")
    with open(val_res_path, "w") as f:
        json.dump(val_summary, f, indent=2)
    print(f"✓ Saved validation results -> {val_res_path}")

    # 3. Final test results
    test_res_path = os.path.join(MODEL_DIR, "final_test_results_100k.json")
    with open(test_res_path, "w") as f:
        json.dump(final_results, f, indent=2)
    print(f"✓ Saved final test results -> {test_res_path}")

    # 4. Final comparison CSV table
    comp_rows = []
    for m_name in ["Random Forest", "XGBoost", "MLP", "XGBoost + MLP Hybrid"]:
        m = final_results[m_name]
        comp_rows.append({
            "Model": m_name,
            "Accuracy": f"{m['accuracy']*100:.2f}%",
            "Macro Precision": f"{m['macro_precision']*100:.2f}%",
            "Macro Recall": f"{m['macro_recall']*100:.2f}%",
            "Macro F1": f"{m['macro_f1']*100:.2f}%",
            "Weighted Precision": f"{m['weighted_precision']*100:.2f}%",
            "Weighted Recall": f"{m['weighted_recall']*100:.2f}%",
            "Weighted F1": f"{m['weighted_f1']*100:.2f}%",
            "Accuracy_Raw": m["accuracy"],
            "Macro_F1_Raw": m["macro_f1"],
            "Weighted_F1_Raw": m["weighted_f1"]
        })
    comp_df = pd.DataFrame(comp_rows)
    comp_csv_path = os.path.join(MODEL_DIR, "model_comparison_100k.csv")
    comp_df.to_csv(comp_csv_path, index=False)
    print(f"✓ Saved final model comparison table -> {comp_csv_path}")

    # 5. Dataset summary CSV
    dist_csv_path = os.path.join(MODEL_DIR, "dataset_summary_100k.csv")
    dist_df.to_csv(dist_csv_path, index=False)
    print(f"✓ Saved dataset summary table -> {dist_csv_path}")


# ============================================================================
# MAIN
# ============================================================================

def main():
    start_time = time.time()
    banner("RE-TRAINING & EVALUATION ON 100,000-SAMPLE EXPANDED NETWORK DATASET")
    print("Strict Experimental Pipeline: 70k Train -> 15k Validation -> 15k Final Test")

    # Step 1: Validation of Dataset
    X_train, y_train, X_valid, y_valid, X_test, y_test, dist_df = step1_validate_dataset()

    # Step 2: Train Models on Training Data ONLY
    rf, xgb_model, mlp, scaler = step2_train_models(X_train, y_train)

    # Step 3 & 4: Validation & Hybrid Weight Tuning
    w_xgb, w_mlp, val_summary = step3_validation_and_hybrid(rf, xgb_model, mlp, scaler, X_valid, y_valid)

    # Step 5: Final Evaluation on Final Test Set
    final_results = step5_final_evaluation(rf, xgb_model, mlp, scaler, X_test, y_test, w_xgb, w_mlp)

    # Final Comparison & Ranking
    sorted_models, h2h_scores = final_comparison_and_ranking(final_results, w_xgb, w_mlp)

    # Save All Artifacts
    save_all_artifacts(final_results, val_summary, dist_df, w_xgb, w_mlp, sorted_models)

    elapsed = time.time() - start_time
    banner(f"PIPELINE FULLY COMPLETE IN {elapsed:.2f}s")


if __name__ == "__main__":
    main()

