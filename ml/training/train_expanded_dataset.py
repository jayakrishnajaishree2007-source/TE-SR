#!/usr/bin/env python3
"""
Expanded Dataset: Full ML Training, Validation, and Final Test Evaluation Pipeline
===================================================================================
Dataset:
  - Training:   expanded_network_train_21000.csv     (21,000 samples)
  - Validation: expanded_network_validation_4500.csv (4,500 samples)
  - Final Test: expanded_network_final_test_4500.csv (4,500 samples)

Models:
  1. Random Forest  (baseline comparison)
  2. XGBoost        (primary individual model)
  3. MLP            (complementary neural-network model)
  4. Proposed XGBoost + MLP Hybrid (weighted probability fusion ensemble)

Workflow:
  Step 1 → Load and validate all three datasets
  Step 2 → Train models on training data ONLY
  Step 3 → Use validation data to tune hyperparameters and select hybrid weights
  Step 4 → Evaluate all models ONCE on completely independent final test data
"""

import os
import sys
import json
import time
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

# ============================================================================
# CONSTANTS
# ============================================================================

FEATURE_ORDER = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

TARGET_COL = "congestion_level"
CLASS_NAMES = ["Low", "Medium", "High"]  # As they appear in the CSV
CLASS_NAMES_UPPER = ["LOW", "MEDIUM", "HIGH"]

# Paths
SCRIPT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(SCRIPT_DIR, "model")

# Data paths — CSV files from user's Downloads
DATA_DIR = os.path.expanduser("~/Downloads") if sys.platform != "win32" else r"C:\Users\jayak\Downloads"
# Override: look for data in the ml/data directory first, then fallback to known locations
DATA_DIR_LOCAL = os.path.join(SCRIPT_DIR, "data")

TRAIN_FILE = "expanded_network_train_21000.csv"
VALID_FILE = "expanded_network_validation_4500.csv"
TEST_FILE = "expanded_network_final_test_4500.csv"


def find_data_file(filename):
    """Search for data file in multiple locations."""
    search_paths = [
        os.path.join(DATA_DIR_LOCAL, filename),
        os.path.join(DATA_DIR, filename),
        os.path.join(SCRIPT_DIR, filename),
        # WSL path mapping
        os.path.join("/mnt/c/Users/jayak/Downloads", filename),
    ]
    for p in search_paths:
        if os.path.isfile(p):
            return p
    raise FileNotFoundError(
        f"Cannot find {filename}. Searched:\n" + "\n".join(f"  - {p}" for p in search_paths)
    )


def print_header(text, char="=", width=80):
    print(f"\n{char * width}")
    print(f"  {text}")
    print(f"{char * width}")


def print_subheader(text, char="-", width=80):
    print(f"\n{char * width}")
    print(f"  {text}")
    print(f"{char * width}")


# ============================================================================
# STEP 1: LOAD AND VALIDATE DATA
# ============================================================================

def load_and_validate():
    print_header("STEP 1: LOAD AND VALIDATE DATA")

    train_path = find_data_file(TRAIN_FILE)
    valid_path = find_data_file(VALID_FILE)
    test_path = find_data_file(TEST_FILE)

    print(f"  Training:   {train_path}")
    print(f"  Validation: {valid_path}")
    print(f"  Final Test: {test_path}")

    df_train = pd.read_csv(train_path)
    df_valid = pd.read_csv(valid_path)
    df_test = pd.read_csv(test_path)

    # Verify sample counts
    print(f"\n  Training samples:   {len(df_train)}")
    print(f"  Validation samples: {len(df_valid)}")
    print(f"  Final test samples: {len(df_test)}")

    # Verify all datasets have the same columns
    for name, df in [("Training", df_train), ("Validation", df_valid), ("Final Test", df_test)]:
        missing_features = [f for f in FEATURE_ORDER if f not in df.columns]
        if missing_features:
            raise ValueError(f"{name} dataset missing features: {missing_features}")
        if TARGET_COL not in df.columns:
            raise ValueError(f"{name} dataset missing target column: {TARGET_COL}")

    # Verify feature names and order match
    train_features = [c for c in df_train.columns if c != TARGET_COL]
    valid_features = [c for c in df_valid.columns if c != TARGET_COL]
    test_features = [c for c in df_test.columns if c != TARGET_COL]

    if train_features != valid_features or train_features != test_features:
        raise ValueError("Feature columns do not match across datasets!")

    print(f"\n  ✓ All 20 features present and matching across all 3 datasets")
    print(f"\n  Feature list:")
    for i, f in enumerate(FEATURE_ORDER, 1):
        print(f"    {i:2d}. {f}")

    # Check for missing values
    for name, df in [("Training", df_train), ("Validation", df_valid), ("Final Test", df_test)]:
        null_count = df[FEATURE_ORDER].isnull().sum().sum()
        target_null = df[TARGET_COL].isnull().sum()
        if null_count > 0 or target_null > 0:
            print(f"  ⚠ {name}: {null_count} missing feature values, {target_null} missing targets")
        else:
            print(f"  ✓ {name}: No missing values")

    # Normalize target labels (capitalize first letter for consistency)
    label_map = {"low": "Low", "medium": "Medium", "high": "High",
                 "Low": "Low", "Medium": "Medium", "High": "High",
                 "LOW": "Low", "MEDIUM": "Medium", "HIGH": "High"}

    for df in [df_train, df_valid, df_test]:
        df[TARGET_COL] = df[TARGET_COL].map(label_map)

    # Verify no unmapped labels
    for name, df in [("Training", df_train), ("Validation", df_valid), ("Final Test", df_test)]:
        unmapped = df[TARGET_COL].isnull().sum()
        if unmapped > 0:
            raw_vals = pd.read_csv(find_data_file(
                TRAIN_FILE if name == "Training" else VALID_FILE if name == "Validation" else TEST_FILE
            ))[TARGET_COL].unique()
            raise ValueError(f"{name}: {unmapped} unmapped labels. Raw values: {raw_vals}")

    # Class distributions
    print(f"\n  Class Distribution:")
    print(f"  {'Class':<10} | {'Training':>10} | {'Validation':>12} | {'Final Test':>12}")
    print(f"  {'-'*10}-+-{'-'*10}-+-{'-'*12}-+-{'-'*12}")
    for cls in CLASS_NAMES:
        tr = (df_train[TARGET_COL] == cls).sum()
        va = (df_valid[TARGET_COL] == cls).sum()
        te = (df_test[TARGET_COL] == cls).sum()
        print(f"  {cls:<10} | {tr:>10} | {va:>12} | {te:>12}")
    print(f"  {'TOTAL':<10} | {len(df_train):>10} | {len(df_valid):>12} | {len(df_test):>12}")

    # Extract features and encode targets
    le = LabelEncoder()
    le.fit(CLASS_NAMES)  # Fit on known order: High=0, Low=1, Medium=2 by default
    # Force consistent ordering: Low=0, Medium=1, High=2
    le.classes_ = np.array(CLASS_NAMES)  # ["Low", "Medium", "High"]

    X_train = df_train[FEATURE_ORDER].values
    y_train = le.transform(df_train[TARGET_COL].values)
    X_valid = df_valid[FEATURE_ORDER].values
    y_valid = le.transform(df_valid[TARGET_COL].values)
    X_test = df_test[FEATURE_ORDER].values
    y_test = le.transform(df_test[TARGET_COL].values)

    print(f"\n  Label encoding: {dict(zip(le.classes_, le.transform(le.classes_)))}")
    print(f"  ✓ Data loading and validation complete")

    return X_train, y_train, X_valid, y_valid, X_test, y_test, le


# ============================================================================
# STEP 2: TRAIN MODELS ON TRAINING DATA ONLY
# ============================================================================

def train_models(X_train, y_train):
    print_header("STEP 2: TRAIN MODELS ON TRAINING DATA ONLY (21,000 samples)")

    os.makedirs(MODEL_DIR, exist_ok=True)

    # --- StandardScaler (fit ONLY on training data) ---
    print_subheader("Fitting StandardScaler on training data")
    scaler = StandardScaler()
    scaler.fit(X_train)
    X_train_scaled = scaler.transform(X_train)
    print(f"  ✓ StandardScaler fitted on {X_train.shape[0]} training samples")
    print(f"    Scaler will be applied (transform only) to validation and test data")

    # --- Random Forest (Baseline) ---
    print_subheader("Training Random Forest (Baseline)")
    t0 = time.time()
    rf_model = RandomForestClassifier(
        n_estimators=300,
        max_depth=None,
        min_samples_split=2,
        min_samples_leaf=1,
        max_features="sqrt",
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    rf_model.fit(X_train, y_train)
    rf_time = time.time() - t0
    print(f"  ✓ Random Forest trained in {rf_time:.2f}s")
    print(f"    n_estimators={rf_model.n_estimators}, max_depth={rf_model.max_depth}")

    # --- XGBoost ---
    print_subheader("Training XGBoost")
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
        n_jobs=-1,
        use_label_encoder=False,
    )
    xgb_model.fit(X_train, y_train)
    xgb_time = time.time() - t0
    print(f"  ✓ XGBoost trained in {xgb_time:.2f}s")
    print(f"    n_estimators={xgb_model.n_estimators}, max_depth={xgb_model.max_depth}, lr={xgb_model.learning_rate}")

    # --- MLP ---
    print_subheader("Training MLP (Neural Network)")
    t0 = time.time()
    mlp_model = MLPClassifier(
        hidden_layer_sizes=(128, 64, 32),
        activation="relu",
        solver="adam",
        alpha=0.001,
        batch_size=64,
        learning_rate="adaptive",
        learning_rate_init=0.001,
        max_iter=500,
        early_stopping=True,
        validation_fraction=0.1,
        n_iter_no_change=20,
        random_state=42,
    )
    mlp_model.fit(X_train_scaled, y_train)
    mlp_time = time.time() - t0
    print(f"  ✓ MLP trained in {mlp_time:.2f}s")
    print(f"    Architecture: {mlp_model.hidden_layer_sizes}")
    print(f"    Iterations:   {mlp_model.n_iter_}")
    print(f"    Activation:   {mlp_model.activation}")

    # --- Save all models ---
    print_subheader("Saving trained models")

    rf_path = os.path.join(MODEL_DIR, "random_forest_expanded.joblib")
    xgb_path = os.path.join(MODEL_DIR, "xgboost_expanded.json")
    mlp_path = os.path.join(MODEL_DIR, "mlp_expanded.joblib")
    scaler_path = os.path.join(MODEL_DIR, "mlp_scaler_expanded.joblib")

    joblib.dump(rf_model, rf_path)
    xgb_model.save_model(xgb_path)
    joblib.dump(mlp_model, mlp_path)
    joblib.dump(scaler, scaler_path)

    print(f"  ✓ Random Forest → {rf_path}")
    print(f"  ✓ XGBoost       → {xgb_path}")
    print(f"  ✓ MLP           → {mlp_path}")
    print(f"  ✓ Scaler        → {scaler_path}")

    # Save training medians for missing value imputation in production
    medians = pd.DataFrame(
        {"feature": FEATURE_ORDER, "median": [np.median(X_train[:, i]) for i in range(len(FEATURE_ORDER))]}
    )
    medians_path = os.path.join(MODEL_DIR, "training_medians_expanded.csv")
    medians.to_csv(medians_path, index=False)
    print(f"  ✓ Training medians → {medians_path}")

    return rf_model, xgb_model, mlp_model, scaler


# ============================================================================
# HELPER: COMPUTE ALL METRICS
# ============================================================================

def compute_all_metrics(y_true, y_pred, class_names):
    """Compute all required metrics for a model."""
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
    cr = classification_report(y_true, y_pred, target_names=class_names, output_dict=True, zero_division=0)
    cr_text = classification_report(y_true, y_pred, target_names=class_names, zero_division=0)

    return {
        "accuracy": acc,
        "precision_per_class": prec_per_class.tolist(),
        "recall_per_class": rec_per_class.tolist(),
        "f1_per_class": f1_per_class.tolist(),
        "macro_precision": prec_macro,
        "macro_recall": rec_macro,
        "macro_f1": f1_macro,
        "weighted_precision": prec_weighted,
        "weighted_recall": rec_weighted,
        "weighted_f1": f1_weighted,
        "confusion_matrix": cm.tolist(),
        "classification_report_dict": cr,
        "classification_report_text": cr_text,
    }


def print_metrics(metrics, model_name, class_names):
    """Pretty-print metrics for a model."""
    print(f"\n  {model_name} Results:")
    print(f"  {'─' * 50}")
    print(f"  Accuracy:            {metrics['accuracy'] * 100:.2f}%")
    print(f"  Macro Precision:     {metrics['macro_precision'] * 100:.2f}%")
    print(f"  Macro Recall:        {metrics['macro_recall'] * 100:.2f}%")
    print(f"  Macro F1-Score:      {metrics['macro_f1'] * 100:.2f}%")
    print(f"  Weighted Precision:  {metrics['weighted_precision'] * 100:.2f}%")
    print(f"  Weighted Recall:     {metrics['weighted_recall'] * 100:.2f}%")
    print(f"  Weighted F1-Score:   {metrics['weighted_f1'] * 100:.2f}%")

    print(f"\n  Per-Class Metrics:")
    print(f"  {'Class':<10} | {'Precision':>10} | {'Recall':>10} | {'F1-Score':>10}")
    print(f"  {'-'*10}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}")
    for i, cls in enumerate(class_names):
        print(f"  {cls:<10} | {metrics['precision_per_class'][i]*100:>9.2f}% | {metrics['recall_per_class'][i]*100:>9.2f}% | {metrics['f1_per_class'][i]*100:>9.2f}%")

    print(f"\n  Classification Report:")
    for line in metrics["classification_report_text"].split("\n"):
        print(f"  {line}")

    print(f"\n  Confusion Matrix:")
    cm = metrics["confusion_matrix"]
    print(f"  {'Actual \\ Predicted':<20} | {'Pred ' + class_names[0]:<12} | {'Pred ' + class_names[1]:<14} | {'Pred ' + class_names[2]:<12}")
    print(f"  {'-'*20}-+-{'-'*12}-+-{'-'*14}-+-{'-'*12}")
    for i, cname in enumerate(class_names):
        print(f"  {'Actual ' + cname:<20} | {cm[i][0]:<12} | {cm[i][1]:<14} | {cm[i][2]:<12}")


# ============================================================================
# STEP 3: VALIDATION — TUNE HYPERPARAMETERS & HYBRID WEIGHTS
# ============================================================================

def validate_and_tune(rf_model, xgb_model, mlp_model, scaler, X_train, y_train, X_valid, y_valid, le):
    print_header("STEP 3: VALIDATION — TUNE HYBRID WEIGHTS (4,500 samples)")
    print(f"  Using validation data ONLY for tuning. No training on validation data.")

    X_valid_scaled = scaler.transform(X_valid)
    class_names = list(le.classes_)

    # --- Individual model validation performance ---
    print_subheader("Individual Model Validation Performance")

    # Random Forest
    rf_pred_val = rf_model.predict(X_valid)
    rf_val_metrics = compute_all_metrics(y_valid, rf_pred_val, class_names)
    print_metrics(rf_val_metrics, "Random Forest (Baseline)", class_names)

    # XGBoost
    xgb_pred_val = xgb_model.predict(X_valid)
    xgb_val_metrics = compute_all_metrics(y_valid, xgb_pred_val, class_names)
    print_metrics(xgb_val_metrics, "XGBoost", class_names)

    # MLP
    mlp_pred_val = mlp_model.predict(X_valid_scaled)
    mlp_val_metrics = compute_all_metrics(y_valid, mlp_pred_val, class_names)
    print_metrics(mlp_val_metrics, "MLP", class_names)

    # --- Hybrid weight tuning ---
    print_subheader("Hybrid Weight Tuning (XGBoost + MLP)")

    # Get probabilities from both models
    xgb_probs_val = xgb_model.predict_proba(X_valid)
    mlp_probs_val = mlp_model.predict_proba(X_valid_scaled)

    # CRITICAL: Verify class ordering alignment
    xgb_classes = xgb_model.classes_
    mlp_classes = mlp_model.classes_
    print(f"\n  XGBoost class order: {xgb_classes}")
    print(f"  MLP class order:     {mlp_classes}")

    # Ensure both models use the same class ordering
    # If they don't, we need to remap the probability columns
    if not np.array_equal(xgb_classes, mlp_classes):
        print("  ⚠ Class ordering mismatch detected — remapping MLP probabilities")
        # Create a mapping from MLP class order to XGBoost class order
        mlp_to_xgb_idx = [np.where(mlp_classes == c)[0][0] for c in xgb_classes]
        mlp_probs_val = mlp_probs_val[:, mlp_to_xgb_idx]
    else:
        print("  ✓ Class ordering is consistent between XGBoost and MLP")

    # Test weight combinations
    weight_combos = [
        (0.50, 0.50),
        (0.60, 0.40),
        (0.70, 0.30),
        (0.80, 0.20),
        (0.90, 0.10),
    ]

    print(f"\n  {'Configuration':<25} | {'Accuracy':>10} | {'Macro P':>10} | {'Macro R':>10} | {'Macro F1':>10} | {'Wtd F1':>10}")
    print(f"  {'-'*25}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}")

    hybrid_results_val = []
    for w_xgb, w_mlp in weight_combos:
        fused_probs = (w_xgb * xgb_probs_val) + (w_mlp * mlp_probs_val)
        fused_probs = fused_probs / np.sum(fused_probs, axis=1, keepdims=True)
        y_pred_hybrid = np.argmax(fused_probs, axis=1)

        # Map back to label encoder's encoding if XGBoost uses different ordering
        # xgb_classes gives us the class labels in the order of probability columns
        # y_pred_hybrid gives us the index into xgb_classes
        y_pred_mapped = xgb_classes[y_pred_hybrid]

        metrics = compute_all_metrics(y_valid, y_pred_mapped, class_names)
        config_name = f"XGB {int(w_xgb*100)}% + MLP {int(w_mlp*100)}%"

        hybrid_results_val.append({
            "config_name": config_name,
            "w_xgb": w_xgb,
            "w_mlp": w_mlp,
            "metrics": metrics,
        })

        print(f"  {config_name:<25} | {metrics['accuracy']*100:>9.2f}% | {metrics['macro_precision']*100:>9.2f}% | {metrics['macro_recall']*100:>9.2f}% | {metrics['macro_f1']*100:>9.2f}% | {metrics['weighted_f1']*100:>9.2f}%")

    # Select best hybrid configuration based on: 1) Accuracy, 2) Macro F1, 3) Weighted F1
    best_hybrid = max(
        hybrid_results_val,
        key=lambda x: (x["metrics"]["accuracy"], x["metrics"]["macro_f1"], x["metrics"]["weighted_f1"])
    )

    print(f"\n  ✓ Selected Best Hybrid Configuration: {best_hybrid['config_name']}")
    print(f"    Validation Accuracy:  {best_hybrid['metrics']['accuracy']*100:.2f}%")
    print(f"    Validation Macro F1:  {best_hybrid['metrics']['macro_f1']*100:.2f}%")
    print(f"    Validation Wtd F1:    {best_hybrid['metrics']['weighted_f1']*100:.2f}%")

    return (
        best_hybrid["w_xgb"],
        best_hybrid["w_mlp"],
        xgb_classes,
        mlp_classes,
        {
            "rf_val": rf_val_metrics,
            "xgb_val": xgb_val_metrics,
            "mlp_val": mlp_val_metrics,
            "hybrid_val_results": hybrid_results_val,
            "best_hybrid_val": best_hybrid,
        }
    )


# ============================================================================
# STEP 4: FINAL EVALUATION ON COMPLETELY INDEPENDENT TEST SET
# ============================================================================

def final_evaluation(rf_model, xgb_model, mlp_model, scaler,
                     X_test, y_test, le,
                     best_w_xgb, best_w_mlp, xgb_classes, mlp_classes):
    print_header("STEP 4: FINAL EVALUATION ON INDEPENDENT TEST SET (4,500 samples)")
    print(f"  This data was NEVER used for training or tuning.")
    print(f"  Evaluating each model exactly ONCE.")

    X_test_scaled = scaler.transform(X_test)
    class_names = list(le.classes_)

    all_final_metrics = {}

    # --- Random Forest ---
    print_subheader("Random Forest (Baseline) — Final Test")
    rf_pred = rf_model.predict(X_test)
    rf_metrics = compute_all_metrics(y_test, rf_pred, class_names)
    print_metrics(rf_metrics, "Random Forest (Baseline)", class_names)
    all_final_metrics["Random Forest"] = rf_metrics

    # --- XGBoost ---
    print_subheader("XGBoost — Final Test")
    xgb_pred = xgb_model.predict(X_test)
    xgb_metrics = compute_all_metrics(y_test, xgb_pred, class_names)
    print_metrics(xgb_metrics, "XGBoost", class_names)
    all_final_metrics["XGBoost"] = xgb_metrics

    # --- MLP ---
    print_subheader("MLP — Final Test")
    mlp_pred = mlp_model.predict(X_test_scaled)
    mlp_metrics = compute_all_metrics(y_test, mlp_pred, class_names)
    print_metrics(mlp_metrics, "MLP", class_names)
    all_final_metrics["MLP"] = mlp_metrics

    # --- Proposed XGBoost + MLP Hybrid ---
    print_subheader(f"Proposed XGBoost + MLP Hybrid (XGB {int(best_w_xgb*100)}% + MLP {int(best_w_mlp*100)}%) — Final Test")

    xgb_probs_test = xgb_model.predict_proba(X_test)
    mlp_probs_test = mlp_model.predict_proba(X_test_scaled)

    # Remap MLP probabilities if class ordering differs
    if not np.array_equal(xgb_classes, mlp_classes):
        mlp_to_xgb_idx = [np.where(mlp_classes == c)[0][0] for c in xgb_classes]
        mlp_probs_test = mlp_probs_test[:, mlp_to_xgb_idx]

    fused_probs = (best_w_xgb * xgb_probs_test) + (best_w_mlp * mlp_probs_test)
    fused_probs = fused_probs / np.sum(fused_probs, axis=1, keepdims=True)
    hybrid_pred_idx = np.argmax(fused_probs, axis=1)
    hybrid_pred = xgb_classes[hybrid_pred_idx]

    hybrid_metrics = compute_all_metrics(y_test, hybrid_pred, class_names)
    print_metrics(hybrid_metrics, f"XGBoost + MLP Hybrid (XGB {int(best_w_xgb*100)}% + MLP {int(best_w_mlp*100)}%)", class_names)
    all_final_metrics["XGBoost + MLP Hybrid"] = hybrid_metrics

    return all_final_metrics


# ============================================================================
# FINAL COMPARISON AND CONCLUSIONS
# ============================================================================

def final_comparison(all_final_metrics, best_w_xgb, best_w_mlp, val_results, le):
    print_header("FINAL MODEL COMPARISON — INDEPENDENT TEST SET")

    class_names = list(le.classes_)

    # Comparison Table
    models = ["Random Forest", "XGBoost", "MLP", "XGBoost + MLP Hybrid"]
    print(f"\n  {'Model':<30} | {'Accuracy':>10} | {'Macro P':>10} | {'Macro R':>10} | {'Macro F1':>10} | {'Wtd F1':>10}")
    print(f"  {'-'*30}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}")

    for model_name in models:
        m = all_final_metrics[model_name]
        label = f"**{model_name}**" if model_name == "XGBoost + MLP Hybrid" else model_name
        print(f"  {model_name:<30} | {m['accuracy']*100:>9.2f}% | {m['macro_precision']*100:>9.2f}% | {m['macro_recall']*100:>9.2f}% | {m['macro_f1']*100:>9.2f}% | {m['weighted_f1']*100:>9.2f}%")

    # Find best for each metric
    print_subheader("Best Performers")
    best_acc_model = max(models, key=lambda m: all_final_metrics[m]["accuracy"])
    best_macro_f1_model = max(models, key=lambda m: all_final_metrics[m]["macro_f1"])
    best_weighted_f1_model = max(models, key=lambda m: all_final_metrics[m]["weighted_f1"])
    best_macro_p_model = max(models, key=lambda m: all_final_metrics[m]["macro_precision"])
    best_macro_r_model = max(models, key=lambda m: all_final_metrics[m]["macro_recall"])

    print(f"  Best Accuracy:        {best_acc_model} ({all_final_metrics[best_acc_model]['accuracy']*100:.2f}%)")
    print(f"  Best Macro Precision: {best_macro_p_model} ({all_final_metrics[best_macro_p_model]['macro_precision']*100:.2f}%)")
    print(f"  Best Macro Recall:    {best_macro_r_model} ({all_final_metrics[best_macro_r_model]['macro_recall']*100:.2f}%)")
    print(f"  Best Macro F1-Score:  {best_macro_f1_model} ({all_final_metrics[best_macro_f1_model]['macro_f1']*100:.2f}%)")
    print(f"  Best Weighted F1:     {best_weighted_f1_model} ({all_final_metrics[best_weighted_f1_model]['weighted_f1']*100:.2f}%)")

    # Determine overall best model (by majority of wins across key metrics)
    from collections import Counter
    wins = Counter([best_acc_model, best_macro_f1_model, best_weighted_f1_model])
    overall_best = wins.most_common(1)[0][0]
    print(f"\n  ★ Best Overall Model: {overall_best}")

    # Key comparison: Hybrid vs standalone XGBoost
    print_subheader("KEY QUESTION: Does the XGBoost + MLP Hybrid Outperform Standalone XGBoost?")

    xgb_m = all_final_metrics["XGBoost"]
    hyb_m = all_final_metrics["XGBoost + MLP Hybrid"]

    print(f"\n  {'Metric':<25} | {'XGBoost':>12} | {'Hybrid':>12} | {'Difference':>12} | {'Winner':>15}")
    print(f"  {'-'*25}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*15}")

    comparisons = [
        ("Accuracy", "accuracy"),
        ("Macro Precision", "macro_precision"),
        ("Macro Recall", "macro_recall"),
        ("Macro F1-Score", "macro_f1"),
        ("Weighted Precision", "weighted_precision"),
        ("Weighted Recall", "weighted_recall"),
        ("Weighted F1-Score", "weighted_f1"),
    ]

    hybrid_wins = 0
    xgb_wins = 0
    ties = 0

    for label, key in comparisons:
        xgb_val = xgb_m[key] * 100
        hyb_val = hyb_m[key] * 100
        diff = hyb_val - xgb_val
        if abs(diff) < 0.005:
            winner = "TIE"
            ties += 1
        elif diff > 0:
            winner = "HYBRID ✓"
            hybrid_wins += 1
        else:
            winner = "XGBoost ✓"
            xgb_wins += 1
        print(f"  {label:<25} | {xgb_val:>11.2f}% | {hyb_val:>11.2f}% | {diff:>+11.2f}% | {winner:>15}")

    print(f"\n  Summary: Hybrid wins {hybrid_wins}, XGBoost wins {xgb_wins}, Ties {ties}")

    if hybrid_wins > xgb_wins:
        print(f"\n  ✓ CONCLUSION: YES — The XGBoost + MLP Hybrid (XGB {int(best_w_xgb*100)}% + MLP {int(best_w_mlp*100)}%)")
        print(f"    outperforms standalone XGBoost on the completely unseen final test dataset.")
    elif xgb_wins > hybrid_wins:
        print(f"\n  ✗ CONCLUSION: NO — Standalone XGBoost outperforms the XGBoost + MLP Hybrid")
        print(f"    on the completely unseen final test dataset.")
    else:
        print(f"\n  ~ CONCLUSION: MIXED — The models perform comparably on the final test dataset.")
        print(f"    The hybrid does not clearly outperform standalone XGBoost.")

    return overall_best


# ============================================================================
# SAVE ALL RESULTS
# ============================================================================

def save_all_results(all_final_metrics, val_results, best_w_xgb, best_w_mlp, overall_best, le):
    print_header("SAVING ALL RESULTS AND ARTIFACTS")

    class_names = list(le.classes_)

    # 1. Final test results
    final_results = {}
    for model_name, metrics in all_final_metrics.items():
        final_results[model_name] = {
            "accuracy": round(metrics["accuracy"] * 100, 4),
            "macro_precision": round(metrics["macro_precision"] * 100, 4),
            "macro_recall": round(metrics["macro_recall"] * 100, 4),
            "macro_f1": round(metrics["macro_f1"] * 100, 4),
            "weighted_precision": round(metrics["weighted_precision"] * 100, 4),
            "weighted_recall": round(metrics["weighted_recall"] * 100, 4),
            "weighted_f1": round(metrics["weighted_f1"] * 100, 4),
            "confusion_matrix": metrics["confusion_matrix"],
            "classification_report": metrics["classification_report_dict"],
        }

    results_path = os.path.join(MODEL_DIR, "expanded_final_test_results.json")
    with open(results_path, "w") as f:
        json.dump(final_results, f, indent=2)
    print(f"  ✓ Final test results → {results_path}")

    # 2. Validation results
    val_save = {
        "rf_validation": {
            "accuracy": round(val_results["rf_val"]["accuracy"] * 100, 4),
            "macro_f1": round(val_results["rf_val"]["macro_f1"] * 100, 4),
            "weighted_f1": round(val_results["rf_val"]["weighted_f1"] * 100, 4),
        },
        "xgb_validation": {
            "accuracy": round(val_results["xgb_val"]["accuracy"] * 100, 4),
            "macro_f1": round(val_results["xgb_val"]["macro_f1"] * 100, 4),
            "weighted_f1": round(val_results["xgb_val"]["weighted_f1"] * 100, 4),
        },
        "mlp_validation": {
            "accuracy": round(val_results["mlp_val"]["accuracy"] * 100, 4),
            "macro_f1": round(val_results["mlp_val"]["macro_f1"] * 100, 4),
            "weighted_f1": round(val_results["mlp_val"]["weighted_f1"] * 100, 4),
        },
        "hybrid_weight_tuning": [
            {
                "config": r["config_name"],
                "w_xgb": r["w_xgb"],
                "w_mlp": r["w_mlp"],
                "accuracy": round(r["metrics"]["accuracy"] * 100, 4),
                "macro_f1": round(r["metrics"]["macro_f1"] * 100, 4),
                "weighted_f1": round(r["metrics"]["weighted_f1"] * 100, 4),
            }
            for r in val_results["hybrid_val_results"]
        ],
        "selected_hybrid_config": {
            "config": val_results["best_hybrid_val"]["config_name"],
            "w_xgb": best_w_xgb,
            "w_mlp": best_w_mlp,
        },
    }

    val_path = os.path.join(MODEL_DIR, "expanded_validation_results.json")
    with open(val_path, "w") as f:
        json.dump(val_save, f, indent=2)
    print(f"  ✓ Validation results → {val_path}")

    # 3. Hybrid configuration
    hybrid_config = {
        "model_name": "Proposed XGBoost + MLP Hybrid Ensemble",
        "architecture": f"Weighted Late Probability Fusion: P_final = ({best_w_xgb}×P_xgb) + ({best_w_mlp}×P_mlp)",
        "optimal_configuration": f"XGB {int(best_w_xgb*100)}% + MLP {int(best_w_mlp*100)}%",
        "w_xgboost": best_w_xgb,
        "w_mlp": best_w_mlp,
        "features_count": len(FEATURE_ORDER),
        "features": FEATURE_ORDER,
        "classes": class_names,
        "dataset": {
            "training_samples": 21000,
            "validation_samples": 4500,
            "final_test_samples": 4500,
        },
        "overall_best_model": overall_best,
        "final_comparison": {
            model_name: {
                "accuracy": round(m["accuracy"] * 100, 4),
                "macro_f1": round(m["macro_f1"] * 100, 4),
                "weighted_f1": round(m["weighted_f1"] * 100, 4),
            }
            for model_name, m in all_final_metrics.items()
        },
    }

    hybrid_config_path = os.path.join(MODEL_DIR, "expanded_hybrid_config.json")
    with open(hybrid_config_path, "w") as f:
        json.dump(hybrid_config, f, indent=2)
    print(f"  ✓ Hybrid configuration → {hybrid_config_path}")

    # 4. Model comparison table (CSV)
    comparison_rows = []
    for model_name in ["Random Forest", "XGBoost", "MLP", "XGBoost + MLP Hybrid"]:
        m = all_final_metrics[model_name]
        comparison_rows.append({
            "Model": model_name,
            "Accuracy (%)": round(m["accuracy"] * 100, 2),
            "Macro Precision (%)": round(m["macro_precision"] * 100, 2),
            "Macro Recall (%)": round(m["macro_recall"] * 100, 2),
            "Macro F1 (%)": round(m["macro_f1"] * 100, 2),
            "Weighted Precision (%)": round(m["weighted_precision"] * 100, 2),
            "Weighted Recall (%)": round(m["weighted_recall"] * 100, 2),
            "Weighted F1 (%)": round(m["weighted_f1"] * 100, 2),
        })

    comp_df = pd.DataFrame(comparison_rows)
    comp_path = os.path.join(MODEL_DIR, "expanded_model_comparison.csv")
    comp_df.to_csv(comp_path, index=False)
    print(f"  ✓ Comparison table → {comp_path}")

    # 5. Label encoder
    le_path = os.path.join(MODEL_DIR, "label_encoder_expanded.joblib")
    joblib.dump(le, le_path)
    print(f"  ✓ Label encoder → {le_path}")

    # List all files
    print_subheader("ALL SAVED FILES")
    saved_files = [
        ("Random Forest Model", os.path.join(MODEL_DIR, "random_forest_expanded.joblib")),
        ("XGBoost Model", os.path.join(MODEL_DIR, "xgboost_expanded.json")),
        ("MLP Model", os.path.join(MODEL_DIR, "mlp_expanded.joblib")),
        ("StandardScaler", os.path.join(MODEL_DIR, "mlp_scaler_expanded.joblib")),
        ("Training Medians", os.path.join(MODEL_DIR, "training_medians_expanded.csv")),
        ("Label Encoder", le_path),
        ("Final Test Results", results_path),
        ("Validation Results", val_path),
        ("Hybrid Configuration", hybrid_config_path),
        ("Model Comparison Table", comp_path),
        ("Training Script", os.path.abspath(__file__)),
    ]

    for desc, path in saved_files:
        exists = "✓" if os.path.exists(path) else "✗"
        print(f"  {exists} {desc:<25} → {path}")


# ============================================================================
# MAIN
# ============================================================================

def main():
    print("\n" + "█" * 80)
    print("  EXPANDED DATASET: ML TRAINING & EVALUATION PIPELINE")
    print("  Network Traffic Congestion Classification (LOW / MEDIUM / HIGH)")
    print("  Training: 21,000 | Validation: 4,500 | Final Test: 4,500")
    print("█" * 80)

    start_time = time.time()

    # Step 1: Load and validate
    X_train, y_train, X_valid, y_valid, X_test, y_test, le = load_and_validate()

    # Step 2: Train on training data only
    rf_model, xgb_model, mlp_model, scaler = train_models(X_train, y_train)

    # Step 3: Validate and tune
    best_w_xgb, best_w_mlp, xgb_classes, mlp_classes, val_results = validate_and_tune(
        rf_model, xgb_model, mlp_model, scaler, X_train, y_train, X_valid, y_valid, le
    )

    # Step 4: Final evaluation (completely independent test set)
    all_final_metrics = final_evaluation(
        rf_model, xgb_model, mlp_model, scaler,
        X_test, y_test, le,
        best_w_xgb, best_w_mlp, xgb_classes, mlp_classes
    )

    # Final comparison and conclusions
    overall_best = final_comparison(all_final_metrics, best_w_xgb, best_w_mlp, val_results, le)

    # Save everything
    save_all_results(all_final_metrics, val_results, best_w_xgb, best_w_mlp, overall_best, le)

    elapsed = time.time() - start_time
    print_header(f"PIPELINE COMPLETE — Total Time: {elapsed:.1f}s")


if __name__ == "__main__":
    main()

