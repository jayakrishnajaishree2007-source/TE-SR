"""
evaluate_corrected_30k.py
=========================
Full evaluation of standalone and hybrid models on the corrected 30,000-record
independent test dataset: network_traffic_test_30000_corrected.csv

Strict rules:
  - NO model retraining
  - NO .fit() on validation or test data
  - Weights selected on VALIDATION SET only (peak_stress_validation_75000.csv)
  - Corrected test dataset used ONLY for final evaluation
  - Stop and emit diagnostic if any model shows extreme anomalous results
"""

import os
import sys
import json
import time
import pickle
import warnings
import traceback
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix,
    precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score
)
from sklearn.preprocessing import label_binarize

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR    = os.path.join(BASE_DIR, "data")
MODEL_DIR   = os.path.join(BASE_DIR, "model")
RESULTS_DIR = os.path.join(BASE_DIR, "results", "corrected_30k_evaluation")
os.makedirs(RESULTS_DIR, exist_ok=True)

TEST_CSV       = os.path.join(DATA_DIR, "network_traffic_test_30000_corrected.csv")
VAL_CSV        = os.path.join(DATA_DIR, "peak_stress_validation_75000.csv")
RF_PATH        = os.path.join(MODEL_DIR, "random_forest_model.pkl")
XGB_PATH       = os.path.join(MODEL_DIR, "xgboost_model.pkl")
MLP_PATH       = os.path.join(MODEL_DIR, "mlp_model.pkl")
SCALER_PATH    = os.path.join(MODEL_DIR, "scaler.pkl")
LE_PATH        = os.path.join(MODEL_DIR, "label_encoder.json")

# ─────────────────────────────────────────────
# CANONICAL 20 FEATURES (from training)
# ─────────────────────────────────────────────
FEATURE_ORDER = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]
TARGET_COL = "congestion_level"
CLASS_NAMES = ["Low", "Medium", "High"]  # label_encoder.json: Low=0, Medium=1, High=2


# ─────────────────────────────────────────────
# UTILITY: Custom markdown table (no tabulate)
# ─────────────────────────────────────────────
def df_to_markdown_custom(df):
    headers = [str(c) for c in df.columns]
    col_widths = {h: max(len(h), 3) for h in headers}
    for _, row in df.iterrows():
        for h in headers:
            col_widths[h] = max(col_widths[h], len(str(row[h])))
    header_line = "| " + " | ".join(f"{h:<{col_widths[h]}}" for h in headers) + " |"
    sep_parts = []
    for h in headers:
        if df[h].dtype in ['int64', 'float64', 'float32', 'int32']:
            sep_parts.append("-" * (col_widths[h] - 1) + ":")
        else:
            sep_parts.append("-" * col_widths[h])
    separator_line = "| " + " | ".join(sep_parts) + " |"
    row_lines = [
        "| " + " | ".join(f"{str(row[h]):<{col_widths[h]}}" for h in headers) + " |"
        for _, row in df.iterrows()
    ]
    return "\n".join([header_line, separator_line] + row_lines)


def sep(title=""):
    print("\n" + "=" * 70)
    if title:
        print(f"  {title}")
        print("=" * 70)


# ─────────────────────────────────────────────
# STEP 1 — INTEGRITY AUDIT of corrected test dataset
# ─────────────────────────────────────────────
sep("STEP 1 — INTEGRITY AUDIT: network_traffic_test_30000_corrected.csv")

print(f"\nLoading: {TEST_CSV}")
df_test = pd.read_csv(TEST_CSV)

print(f"\n[1a] Shape: {df_test.shape}")
print(f"[1b] Columns ({len(df_test.columns)}): {list(df_test.columns)}")

# Feature order check
missing_features = [f for f in FEATURE_ORDER if f not in df_test.columns]
extra_features   = [c for c in df_test.columns if c not in FEATURE_ORDER + [TARGET_COL]]
print(f"\n[1c] Missing features: {missing_features}")
print(f"[1d] Extra  columns : {extra_features}")

# Target column
if TARGET_COL in df_test.columns:
    print(f"\n[1e] Target column '{TARGET_COL}' present ✓")
else:
    print(f"\n[1e] ✗ FATAL: Target column '{TARGET_COL}' NOT FOUND. Aborting.")
    sys.exit(1)

# Class distribution
dist = df_test[TARGET_COL].value_counts().sort_index()
print(f"\n[1f] Class distribution:\n{dist}")
expected = {"Low": 5000, "Medium": 7000, "High": 18000}
for cls, cnt in expected.items():
    actual = dist.get(cls, 0)
    status = "✓" if actual == cnt else f"✗ MISMATCH (expected {cnt})"
    print(f"     {cls}: {actual} {status}")

# Missing values
mv = df_test[FEATURE_ORDER].isnull().sum()
total_mv = mv.sum()
print(f"\n[1g] Missing values in features: {total_mv} {'✓' if total_mv == 0 else '✗ PROBLEM'}")
if total_mv > 0:
    print(mv[mv > 0])

# Infinite values
inf_count = np.isinf(df_test[FEATURE_ORDER].values).sum()
print(f"[1h] Infinite values: {inf_count} {'✓' if inf_count == 0 else '✗ PROBLEM'}")

# Duplicate rows (feature space only)
dup_count = df_test[FEATURE_ORDER].duplicated().sum()
print(f"[1i] Exact duplicate feature rows: {dup_count}")

# Feature order match
test_feat_order = [c for c in df_test.columns if c in FEATURE_ORDER]
order_match = test_feat_order == FEATURE_ORDER
print(f"\n[1j] Feature order matches training pipeline: {'✓ YES' if order_match else '✗ NO — will reorder'}")
if not order_match:
    print(f"     CSV order : {test_feat_order}")
    print(f"     Train order: {FEATURE_ORDER}")

if missing_features:
    print("\n✗ FATAL: Required features missing from test dataset. Aborting.")
    sys.exit(1)
if dist.get("Low", 0) == 0 or dist.get("Medium", 0) == 0 or dist.get("High", 0) == 0:
    print("\n✗ FATAL: One or more classes missing from test dataset. Aborting.")
    sys.exit(1)

print("\n✓ Integrity audit PASSED — proceeding with evaluation.")

# Extract X_test, y_test (enforce canonical feature order)
X_test_raw = df_test[FEATURE_ORDER].values.astype(np.float64)
y_test_str  = df_test[TARGET_COL].values


# ─────────────────────────────────────────────
# STEP 2 — LOAD FROZEN MODELS & ARTIFACTS
# ─────────────────────────────────────────────
sep("STEP 2 — LOAD FROZEN MODELS")

with open(RF_PATH, "rb") as f:
    rf_model = pickle.load(f)
print(f"[2a] Random Forest loaded — classes_: {rf_model.classes_}")

with open(XGB_PATH, "rb") as f:
    xgb_model = pickle.load(f)
print(f"[2b] XGBoost loaded     — classes_: {xgb_model.classes_}")

with open(MLP_PATH, "rb") as f:
    mlp_model = pickle.load(f)
print(f"[2c] MLP loaded         — classes_: {mlp_model.classes_}")

with open(SCALER_PATH, "rb") as f:
    scaler = pickle.load(f)
print(f"[2d] Scaler loaded (StandardScaler) ✓")

with open(LE_PATH, "r") as f:
    le_raw = json.load(f)
print(f"[2e] Label encoder raw: {le_raw}")

# Handle nested label_encoder.json structure
if "class_to_idx" in le_raw:
    le_str2int = le_raw["class_to_idx"]  # {"Low":0,"Medium":1,"High":2,"LOW":0,...}
elif isinstance(list(le_raw.values())[0], int):
    le_str2int = le_raw  # flat {"Low":0, "Medium":1, "High":2}
else:
    raise ValueError(f"Unexpected label_encoder.json structure: {le_raw}")

print(f"[2e] str→int mapping: { {k:v for k,v in le_str2int.items() if k in ['Low','Medium','High']} }")

# Map test labels (string) → int; try both capitalizations
def map_label(s):
    if s in le_str2int:
        return le_str2int[s]
    s_cap = s.capitalize()
    if s_cap in le_str2int:
        return le_str2int[s_cap]
    raise KeyError(f"Label '{s}' not found in encoder. Available: {list(le_str2int.keys())}")

y_test_int = np.array([map_label(s) for s in y_test_str])

# Scaled test features (for MLP)
X_test_scaled = scaler.transform(X_test_raw)   # .transform() ONLY — never .fit()
print(f"\n[2f] X_test_raw   shape: {X_test_raw.shape}")
print(f"[2g] X_test_scaled shape: {X_test_scaled.shape}")

# Verify classes_ ordering for all three models
for name, mdl in [("RF", rf_model), ("XGB", xgb_model), ("MLP", mlp_model)]:
    expected_classes = np.array([0, 1, 2])
    if not np.array_equal(mdl.classes_, expected_classes):
        print(f"✗ FATAL: {name} classes_ {mdl.classes_} ≠ [0,1,2]. Aborting.")
        sys.exit(1)
    print(f"[2h] {name} classes_ = {mdl.classes_} ✓")


# ─────────────────────────────────────────────
# STEP 3 — LOAD VALIDATION DATASET & ENCODE
# ─────────────────────────────────────────────
sep("STEP 3 — LOAD VALIDATION DATASET FOR WEIGHT SELECTION")

print(f"\nLoading: {VAL_CSV}")
df_val = pd.read_csv(VAL_CSV)
print(f"Validation shape: {df_val.shape}")

X_val_raw    = df_val[FEATURE_ORDER].values.astype(np.float64)
y_val_str    = df_val[TARGET_COL].values
y_val_int    = np.array([map_label(s) for s in y_val_str])
X_val_scaled = scaler.transform(X_val_raw)

print(f"Validation distribution: {pd.Series(y_val_str).value_counts().to_dict()}")

# Pre-compute probability matrices for validation set
print("\nComputing probabilities on validation set ...")
val_proba_rf  = rf_model.predict_proba(X_val_raw)     # shape (N,3), cols=[0,1,2]=[Low,Med,High]
val_proba_xgb = xgb_model.predict_proba(X_val_raw)
val_proba_mlp = mlp_model.predict_proba(X_val_scaled)
print(f"  RF  val proba shape: {val_proba_rf.shape}, col0 sum: {val_proba_rf[:,0].sum():.2f}")
print(f"  XGB val proba shape: {val_proba_xgb.shape}, col0 sum: {val_proba_xgb[:,0].sum():.2f}")
print(f"  MLP val proba shape: {val_proba_mlp.shape}, col0 sum: {val_proba_mlp[:,0].sum():.2f}")


# ─────────────────────────────────────────────
# STEP 4 — WEIGHT SELECTION ON VALIDATION SET
# ─────────────────────────────────────────────
sep("STEP 4 — HYBRID WEIGHT SELECTION (Validation Set Only)")

WEIGHT_PAIRS = [
    (0.50, 0.50), (0.60, 0.40), (0.40, 0.60),
    (0.70, 0.30), (0.30, 0.70), (0.80, 0.20), (0.20, 0.80)
]

def evaluate_hybrid_on_val(proba_a, proba_b, w_a, w_b, y_true):
    """Fused probability prediction and metrics on validation set."""
    fused = w_a * proba_a + w_b * proba_b
    preds = np.argmax(fused, axis=1)
    acc  = accuracy_score(y_true, preds)
    mf1  = f1_score(y_true, preds, average="macro", zero_division=0)
    mr   = recall_score(y_true, preds, average="macro", zero_division=0)
    return {"accuracy": acc, "macro_f1": mf1, "macro_recall": mr}

weight_results = []

HYBRID_PAIRS = {
    "XGBoost+RF":  (val_proba_xgb, val_proba_rf,  "XGB", "RF"),
    "RF+MLP":      (val_proba_rf,  val_proba_mlp,  "RF",  "MLP"),
    "XGBoost+MLP": (val_proba_xgb, val_proba_mlp,  "XGB", "MLP"),
}

best_weights = {}

for hybrid_name, (pa, pb, label_a, label_b) in HYBRID_PAIRS.items():
    print(f"\n--- {hybrid_name} weight grid search ---")
    rows = []
    for w_a, w_b in WEIGHT_PAIRS:
        m = evaluate_hybrid_on_val(pa, pb, w_a, w_b, y_val_int)
        row = {
            "hybrid": hybrid_name,
            f"w_{label_a}": w_a,
            f"w_{label_b}": w_b,
            "accuracy":     round(m["accuracy"] * 100, 4),
            "macro_recall": round(m["macro_recall"] * 100, 4),
            "macro_f1":     round(m["macro_f1"] * 100, 4),
        }
        rows.append(row)
        print(f"  w_{label_a}={w_a:.2f} w_{label_b}={w_b:.2f} | "
              f"MacroF1={m['macro_f1']*100:.4f}% | "
              f"MacroRecall={m['macro_recall']*100:.4f}% | "
              f"Acc={m['accuracy']*100:.4f}%")
        weight_results.append(row)

    # Select best: sort by macro_f1 desc, then macro_recall desc, then accuracy desc
    best_row = sorted(rows, key=lambda x: (x["macro_f1"], x["macro_recall"], x["accuracy"]), reverse=True)[0]
    best_weights[hybrid_name] = best_row
    print(f"  → BEST: w_{label_a}={best_row[f'w_{label_a}']:.2f} w_{label_b}={best_row[f'w_{label_b}']:.2f} "
          f"(MacroF1={best_row['macro_f1']}%)")

# Save weight selection results
df_weights = pd.DataFrame(weight_results)
df_weights.to_csv(os.path.join(RESULTS_DIR, "validation_weight_selection.csv"), index=False)

selected_weights_json = {}
for hname, brow in best_weights.items():
    selected_weights_json[hname] = {k: v for k, v in brow.items()}
with open(os.path.join(RESULTS_DIR, "selected_hybrid_weights.json"), "w") as f:
    json.dump(selected_weights_json, f, indent=2)

print("\n\n=== FROZEN WEIGHTS SUMMARY ===")
for hname, brow in best_weights.items():
    print(f"  {hname}: {brow}")


# ─────────────────────────────────────────────
# STEP 5 — PRE-COMPUTE TEST PROBABILITIES
# ─────────────────────────────────────────────
sep("STEP 5 — COMPUTE TEST SET PROBABILITIES")

t0 = time.perf_counter()
test_proba_rf = rf_model.predict_proba(X_test_raw)
rf_inf_time   = time.perf_counter() - t0

t0 = time.perf_counter()
test_proba_xgb = xgb_model.predict_proba(X_test_raw)
xgb_inf_time   = time.perf_counter() - t0

t0 = time.perf_counter()
test_proba_mlp = mlp_model.predict_proba(X_test_scaled)
mlp_inf_time   = time.perf_counter() - t0

print(f"RF  test proba: {test_proba_rf.shape}  | inference: {rf_inf_time*1000:.1f} ms")
print(f"XGB test proba: {test_proba_xgb.shape} | inference: {xgb_inf_time*1000:.1f} ms")
print(f"MLP test proba: {test_proba_mlp.shape} | inference: {mlp_inf_time*1000:.1f} ms")

# Sanity check a few raw probabilities
print("\n[5a] First 3 RF  proba rows (cols = Low, Med, High):")
print(test_proba_rf[:3])
print("[5b] First 3 XGB proba rows:")
print(test_proba_xgb[:3])
print("[5c] First 3 MLP proba rows:")
print(test_proba_mlp[:3])


# ─────────────────────────────────────────────
# STEP 6 — EVALUATE ALL MODELS
# ─────────────────────────────────────────────
sep("STEP 6 — FULL EVALUATION ON CORRECTED 30K TEST SET")

# Binarize for ROC-AUC (OvR)
classes_int = [0, 1, 2]
y_bin       = label_binarize(y_test_int, classes=classes_int)

def get_model_size(path):
    try:
        return os.path.getsize(path) / (1024 * 1024)  # MB
    except:
        return np.nan

MODEL_SIZES = {
    "Random Forest":       get_model_size(RF_PATH),
    "XGBoost":             get_model_size(XGB_PATH),
    "MLP":                 get_model_size(MLP_PATH),
    "XGBoost+RF":          get_model_size(RF_PATH) + get_model_size(XGB_PATH),
    "RF+MLP":              get_model_size(RF_PATH) + get_model_size(MLP_PATH),
    "XGBoost+MLP":         get_model_size(XGB_PATH) + get_model_size(MLP_PATH),
}

def compute_metrics(y_true, y_pred, y_proba, inf_time_s, model_name, model_type, weight_str="—"):
    acc   = accuracy_score(y_true, y_pred)
    mp    = precision_score(y_true, y_pred, average="macro",    zero_division=0)
    mr    = recall_score(   y_true, y_pred, average="macro",    zero_division=0)
    mf1   = f1_score(       y_true, y_pred, average="macro",    zero_division=0)
    wp    = precision_score(y_true, y_pred, average="weighted", zero_division=0)
    wr    = recall_score(   y_true, y_pred, average="weighted", zero_division=0)
    wf1   = f1_score(       y_true, y_pred, average="weighted", zero_division=0)

    # Per-class
    per_p  = precision_score(y_true, y_pred, average=None, labels=[0,1,2], zero_division=0)
    per_r  = recall_score(   y_true, y_pred, average=None, labels=[0,1,2], zero_division=0)
    per_f1 = f1_score(       y_true, y_pred, average=None, labels=[0,1,2], zero_division=0)

    # ROC-AUC (OvR)
    try:
        y_bin_local = label_binarize(y_true, classes=[0,1,2])
        roc_auc = roc_auc_score(y_bin_local, y_proba, multi_class="ovr", average="macro")
    except Exception as e:
        roc_auc = np.nan
        print(f"  [ROC-AUC error for {model_name}]: {e}")

    # PR-AUC (macro average over classes)
    try:
        y_bin_local = label_binarize(y_true, classes=[0,1,2])
        pr_aucs = []
        for ci in range(3):
            ap = average_precision_score(y_bin_local[:, ci], y_proba[:, ci])
            pr_aucs.append(ap)
        pr_auc = np.mean(pr_aucs)
    except Exception as e:
        pr_auc = np.nan

    # HIGH-class analysis (class index 2)
    cm = confusion_matrix(y_true, y_pred, labels=[0,1,2])
    # cm rows = actual, cols = predicted  → LOW=0, MED=1, HIGH=2
    total_high          = int(np.sum(y_true == 2))
    correct_high        = int(cm[2, 2])
    high_as_medium      = int(cm[2, 1])
    high_as_low         = int(cm[2, 0])

    return {
        "Model":            model_name,
        "Type":             model_type,
        "Selected Weight":  weight_str,
        "Accuracy":         round(acc  * 100, 4),
        "Macro Precision":  round(mp   * 100, 4),
        "Macro Recall":     round(mr   * 100, 4),
        "Macro F1":         round(mf1  * 100, 4),
        "Weighted Precision": round(wp * 100, 4),
        "Weighted Recall":    round(wr * 100, 4),
        "Weighted F1":        round(wf1* 100, 4),
        "Low Precision":    round(per_p[0]  * 100, 4),
        "Low Recall":       round(per_r[0]  * 100, 4),
        "Low F1":           round(per_f1[0] * 100, 4),
        "Medium Precision": round(per_p[1]  * 100, 4),
        "Medium Recall":    round(per_r[1]  * 100, 4),
        "Medium F1":        round(per_f1[1] * 100, 4),
        "HIGH Precision":   round(per_p[2]  * 100, 4),
        "HIGH Recall":      round(per_r[2]  * 100, 4),
        "HIGH F1":          round(per_f1[2] * 100, 4),
        "ROC-AUC":          round(roc_auc, 6) if not np.isnan(roc_auc) else "N/A",
        "PR-AUC":           round(pr_auc,  6) if not np.isnan(pr_auc)  else "N/A",
        "Inference Time (ms)": round(inf_time_s * 1000, 2),
        "Model Size (MB)":     round(MODEL_SIZES.get(model_name, np.nan), 3),
        # HIGH-congestion breakdown
        "Total HIGH":           total_high,
        "Correct HIGH":         correct_high,
        "HIGH as MEDIUM":       high_as_medium,
        "HIGH as LOW":          high_as_low,
        # Store for plotting
        "_cm": cm,
        "_y_pred": y_pred,
        "_y_proba": y_proba,
    }

all_results = []
cm_dict     = {}
report_texts = {}

# --- Standalone: Random Forest ---
print("\n[6.1] Random Forest ...")
t0 = time.perf_counter()
rf_preds = rf_model.predict(X_test_raw)
rf_time  = time.perf_counter() - t0
rf_res = compute_metrics(y_test_int, rf_preds, test_proba_rf, rf_time, "Random Forest", "Standalone")
cm_dict["Random Forest"] = rf_res["_cm"]
report_texts["Random Forest"] = classification_report(
    y_test_int, rf_preds, target_names=CLASS_NAMES, digits=4, zero_division=0)
print(f"  Accuracy={rf_res['Accuracy']}%  MacroF1={rf_res['Macro F1']}%  HIGH Recall={rf_res['HIGH Recall']}%")
all_results.append(rf_res)

# --- Standalone: XGBoost ---
print("\n[6.2] XGBoost ...")
t0 = time.perf_counter()
xgb_preds = xgb_model.predict(X_test_raw)
xgb_time  = time.perf_counter() - t0
xgb_res = compute_metrics(y_test_int, xgb_preds, test_proba_xgb, xgb_time, "XGBoost", "Standalone")
cm_dict["XGBoost"] = xgb_res["_cm"]
report_texts["XGBoost"] = classification_report(
    y_test_int, xgb_preds, target_names=CLASS_NAMES, digits=4, zero_division=0)
print(f"  Accuracy={xgb_res['Accuracy']}%  MacroF1={xgb_res['Macro F1']}%  HIGH Recall={xgb_res['HIGH Recall']}%")
all_results.append(xgb_res)

# --- Standalone: MLP ---
print("\n[6.3] MLP ...")
t0 = time.perf_counter()
mlp_preds = mlp_model.predict(X_test_scaled)
mlp_time  = time.perf_counter() - t0
mlp_res = compute_metrics(y_test_int, mlp_preds, test_proba_mlp, mlp_time, "MLP", "Standalone")
cm_dict["MLP"] = mlp_res["_cm"]
report_texts["MLP"] = classification_report(
    y_test_int, mlp_preds, target_names=CLASS_NAMES, digits=4, zero_division=0)
print(f"  Accuracy={mlp_res['Accuracy']}%  MacroF1={mlp_res['Macro F1']}%  HIGH Recall={mlp_res['HIGH Recall']}%")
all_results.append(mlp_res)

# ─── MANDATORY SANITY CHECK ───
sep("MANDATORY SANITY CHECK — RF and XGB must detect HIGH records")
anomaly_found = False
for res, name in [(rf_res, "Random Forest"), (xgb_res, "XGBoost")]:
    high_r = res["HIGH Recall"]
    if high_r == 0.0:
        print(f"✗ ANOMALY DETECTED: {name} HIGH Recall = 0% → 0/{res['Total HIGH']} HIGH detected!")
        anomaly_found = True
    elif high_r >= 99.99:
        print(f"⚠ SUSPICIOUS: {name} HIGH Recall = {high_r}% (near-perfect, verify dataset)")
        anomaly_found = True
    else:
        print(f"✓ {name} HIGH Recall = {high_r}%  ({res['Correct HIGH']}/{res['Total HIGH']} correct) ✓")

if anomaly_found:
    print("\n✗ STOPPING: Anomalous results detected on corrected dataset.")
    print("  Please inspect the dataset and model artifacts before proceeding.")
    sys.exit(2)
else:
    print("\n✓ Sanity check PASSED — proceeding with hybrid evaluation.")


# ─────────────────────────────────────────────
# STEP 7 — HYBRID EVALUATION (frozen weights)
# ─────────────────────────────────────────────
sep("STEP 7 — HYBRID MODEL EVALUATION ON CORRECTED 30K TEST SET")

def hybrid_eval(proba_a, proba_b, w_a, w_b, label_a, label_b,
                y_true, model_name, weight_str):
    t0 = time.perf_counter()
    fused = w_a * proba_a + w_b * proba_b
    preds = np.argmax(fused, axis=1)
    inf_t = time.perf_counter() - t0
    res = compute_metrics(y_true, preds, fused, inf_t, model_name, "Hybrid", weight_str)
    return res, preds, fused

# --- XGBoost + RF ---
bw_xgb_rf = best_weights["XGBoost+RF"]
# Determine weight keys dynamically
w_xgb_rf_key = [k for k in bw_xgb_rf if k.startswith("w_XGB")][0]
w_rf_rf_key  = [k for k in bw_xgb_rf if k.startswith("w_RF")][0]
w_xgb_v = bw_xgb_rf[w_xgb_rf_key]
w_rf_v  = bw_xgb_rf[w_rf_rf_key]
wstr_xrf = f"XGB={w_xgb_v:.0%} RF={w_rf_v:.0%}"
print(f"\n[7.1] XGBoost + RF  ({wstr_xrf}) ...")
xrf_res, xrf_preds, xrf_proba = hybrid_eval(
    test_proba_xgb, test_proba_rf, w_xgb_v, w_rf_v,
    "XGB", "RF", y_test_int, "XGBoost+RF", wstr_xrf)
cm_dict["XGBoost+RF"] = xrf_res["_cm"]
report_texts["XGBoost+RF"] = classification_report(
    y_test_int, xrf_preds, target_names=CLASS_NAMES, digits=4, zero_division=0)
print(f"  Accuracy={xrf_res['Accuracy']}%  MacroF1={xrf_res['Macro F1']}%  HIGH Recall={xrf_res['HIGH Recall']}%")
all_results.append(xrf_res)

# --- RF + MLP ---
bw_rf_mlp = best_weights["RF+MLP"]
w_rf_key  = [k for k in bw_rf_mlp if k.startswith("w_RF")][0]
w_mlp_key = [k for k in bw_rf_mlp if k.startswith("w_MLP")][0]
w_rf_v2   = bw_rf_mlp[w_rf_key]
w_mlp_v2  = bw_rf_mlp[w_mlp_key]
wstr_rfm  = f"RF={w_rf_v2:.0%} MLP={w_mlp_v2:.0%}"
print(f"\n[7.2] RF + MLP  ({wstr_rfm}) ...")
rfm_res, rfm_preds, rfm_proba = hybrid_eval(
    test_proba_rf, test_proba_mlp, w_rf_v2, w_mlp_v2,
    "RF", "MLP", y_test_int, "RF+MLP", wstr_rfm)
cm_dict["RF+MLP"] = rfm_res["_cm"]
report_texts["RF+MLP"] = classification_report(
    y_test_int, rfm_preds, target_names=CLASS_NAMES, digits=4, zero_division=0)
print(f"  Accuracy={rfm_res['Accuracy']}%  MacroF1={rfm_res['Macro F1']}%  HIGH Recall={rfm_res['HIGH Recall']}%")
all_results.append(rfm_res)

# --- XGBoost + MLP ---
bw_xgb_mlp = best_weights["XGBoost+MLP"]
w_xgb_key2 = [k for k in bw_xgb_mlp if k.startswith("w_XGB")][0]
w_mlp_key2 = [k for k in bw_xgb_mlp if k.startswith("w_MLP")][0]
w_xgb_v2   = bw_xgb_mlp[w_xgb_key2]
w_mlp_v3   = bw_xgb_mlp[w_mlp_key2]
wstr_xm    = f"XGB={w_xgb_v2:.0%} MLP={w_mlp_v3:.0%}"
print(f"\n[7.3] XGBoost + MLP  ({wstr_xm}) ...")
xm_res, xm_preds, xm_proba = hybrid_eval(
    test_proba_xgb, test_proba_mlp, w_xgb_v2, w_mlp_v3,
    "XGB", "MLP", y_test_int, "XGBoost+MLP", wstr_xm)
cm_dict["XGBoost+MLP"] = xm_res["_cm"]
report_texts["XGBoost+MLP"] = classification_report(
    y_test_int, xm_preds, target_names=CLASS_NAMES, digits=4, zero_division=0)
print(f"  Accuracy={xm_res['Accuracy']}%  MacroF1={xm_res['Macro F1']}%  HIGH Recall={xm_res['HIGH Recall']}%")
all_results.append(xm_res)


# ─────────────────────────────────────────────
# STEP 8 — SAVE CSV / JSON RESULTS
# ─────────────────────────────────────────────
sep("STEP 8 — SAVE RESULTS")

# Strip internal keys before saving
INTERNAL_KEYS = ["_cm", "_y_pred", "_y_proba"]

def clean_res(r):
    return {k: v for k, v in r.items() if k not in INTERNAL_KEYS}

df_all = pd.DataFrame([clean_res(r) for r in all_results])

# Overall comparison
df_all.to_csv(os.path.join(RESULTS_DIR, "overall_comparison_corrected_30k.csv"), index=False)
print("[8a] overall_comparison_corrected_30k.csv saved")

# Hybrid-only comparison
hybrid_names = ["XGBoost+RF", "RF+MLP", "XGBoost+MLP"]
df_hybrid = df_all[df_all["Model"].isin(hybrid_names)].copy()
df_hybrid.to_csv(os.path.join(RESULTS_DIR, "hybrid_comparison_corrected_30k.csv"), index=False)
print("[8b] hybrid_comparison_corrected_30k.csv saved")

# HIGH-congestion analysis
high_cols = ["Model", "Type", "Total HIGH", "Correct HIGH", "HIGH as MEDIUM",
             "HIGH as LOW", "HIGH Precision", "HIGH Recall", "HIGH F1"]
df_high = df_all[high_cols].copy()
df_high.to_csv(os.path.join(RESULTS_DIR, "high_congestion_analysis_corrected_30k.csv"), index=False)
print("[8c] high_congestion_analysis_corrected_30k.csv saved")

# Per-class metrics
per_class_rows = []
for r in all_results:
    for cls in ["Low", "Medium", "High"]:
        pfx = "HIGH" if cls == "High" else cls
        per_class_rows.append({
            "Model": r["Model"], "Type": r["Type"], "Class": cls,
            "Precision": r[f"{pfx} Precision"],
            "Recall":    r[f"{pfx} Recall"],
            "F1":        r[f"{pfx} F1"],
        })
df_per = pd.DataFrame(per_class_rows)
df_per.to_csv(os.path.join(RESULTS_DIR, "per_class_metrics_corrected_30k.csv"), index=False)
print("[8d] per_class_metrics_corrected_30k.csv saved")

# JSON dump
metrics_json = {r["Model"]: clean_res(r) for r in all_results}
with open(os.path.join(RESULTS_DIR, "corrected_30k_metrics.json"), "w") as f:
    json.dump(metrics_json, f, indent=2)
print("[8e] corrected_30k_metrics.json saved")

# Classification reports TXT
report_path = os.path.join(RESULTS_DIR, "classification_reports_corrected_30k.txt")
with open(report_path, "w") as f:
    for mname, rpt in report_texts.items():
        f.write(f"\n{'='*60}\n{mname}\n{'='*60}\n")
        f.write(rpt + "\n")
print("[8f] classification_reports_corrected_30k.txt saved")

# Weight selection CSV
# already saved in Step 4
print("[8g] validation_weight_selection.csv already saved in Step 4")
print("[8h] selected_hybrid_weights.json already saved in Step 4")


# ─────────────────────────────────────────────
# STEP 9 — VISUALISATIONS
# ─────────────────────────────────────────────
sep("STEP 9 — VISUALISATIONS")

MODEL_ORDER = ["Random Forest", "XGBoost", "MLP", "XGBoost+RF", "RF+MLP", "XGBoost+MLP"]
COLORS = {
    "Random Forest": "#2196F3",
    "XGBoost":       "#4CAF50",
    "MLP":           "#FF9800",
    "XGBoost+RF":    "#9C27B0",
    "RF+MLP":        "#F44336",
    "XGBoost+MLP":   "#00BCD4",
}

df_plot = df_all.set_index("Model").reindex(MODEL_ORDER)

# ── 9a. Composite Confusion Matrices ──
fig, axes = plt.subplots(2, 3, figsize=(18, 12))
fig.suptitle("Confusion Matrices — Corrected 30K Test Set", fontsize=16, fontweight="bold")
for ax, mname in zip(axes.flatten(), MODEL_ORDER):
    cm_m = cm_dict[mname]
    im = ax.imshow(cm_m, interpolation="nearest", cmap="Blues")
    ax.set_title(mname, fontsize=12, fontweight="bold")
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_xticks([0, 1, 2])
    ax.set_yticks([0, 1, 2])
    ax.set_xticklabels(CLASS_NAMES)
    ax.set_yticklabels(CLASS_NAMES)
    for i in range(3):
        for j in range(3):
            val = cm_m[i, j]
            ax.text(j, i, f"{val:,}", ha="center", va="center",
                    color="white" if val > cm_m.max() * 0.6 else "black", fontsize=10)
    fig.colorbar(im, ax=ax)
plt.tight_layout(rect=[0, 0, 1, 0.95])
plt.savefig(os.path.join(RESULTS_DIR, "composite_confusion_matrices_corrected_30k.png"), dpi=120)
plt.close()
print("[9a] composite_confusion_matrices_corrected_30k.png saved")

# ── 9b. Grouped Performance Bar Chart ──
metrics_to_plot = ["Accuracy", "Macro F1", "Weighted F1", "HIGH Recall"]
x = np.arange(len(MODEL_ORDER))
width = 0.18

fig, ax = plt.subplots(figsize=(16, 7))
for i, metric in enumerate(metrics_to_plot):
    vals = [float(df_plot.loc[m, metric]) for m in MODEL_ORDER]
    bars = ax.bar(x + i * width, vals, width, label=metric)
    for bar, val in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2., bar.get_height() + 0.3,
                f"{val:.1f}", ha="center", va="bottom", fontsize=7, rotation=45)

ax.set_xlabel("Model", fontsize=12)
ax.set_ylabel("Score (%)", fontsize=12)
ax.set_title("Performance Comparison — Corrected 30K Test Set", fontsize=14, fontweight="bold")
ax.set_xticks(x + width * 1.5)
ax.set_xticklabels(MODEL_ORDER, rotation=15, ha="right")
ax.legend(loc="lower right")
ax.set_ylim(0, 115)
ax.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "grouped_performance_comparison_corrected_30k.png"), dpi=120)
plt.close()
print("[9b] grouped_performance_comparison_corrected_30k.png saved")

# ── 9c. HIGH-Congestion Detection Chart ──
fig, ax = plt.subplots(figsize=(14, 6))
high_recalls = [float(df_plot.loc[m, "HIGH Recall"]) for m in MODEL_ORDER]
high_f1s     = [float(df_plot.loc[m, "HIGH F1"])     for m in MODEL_ORDER]
high_precs   = [float(df_plot.loc[m, "HIGH Precision"]) for m in MODEL_ORDER]

x = np.arange(len(MODEL_ORDER))
w = 0.25
bars1 = ax.bar(x - w, high_precs,   w, label="HIGH Precision", color="#2196F3", alpha=0.85)
bars2 = ax.bar(x,     high_recalls, w, label="HIGH Recall",    color="#F44336", alpha=0.85)
bars3 = ax.bar(x + w, high_f1s,     w, label="HIGH F1",        color="#4CAF50", alpha=0.85)

for bars in [bars1, bars2, bars3]:
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2., h + 0.3,
                f"{h:.1f}", ha="center", va="bottom", fontsize=8)

ax.set_xticks(x)
ax.set_xticklabels(MODEL_ORDER, rotation=15, ha="right")
ax.set_ylabel("Score (%)", fontsize=12)
ax.set_title("HIGH-Congestion Detection — Corrected 30K Test Set\n(18,000 HIGH records)",
             fontsize=13, fontweight="bold")
ax.legend()
ax.set_ylim(0, 115)
ax.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "high_congestion_detection_comparison_corrected_30k.png"), dpi=120)
plt.close()
print("[9c] high_congestion_detection_comparison_corrected_30k.png saved")

# ── 9d. Inference Time Chart ──
fig, ax = plt.subplots(figsize=(12, 5))
inf_times = [float(df_plot.loc[m, "Inference Time (ms)"]) for m in MODEL_ORDER]
bar_colors = [COLORS[m] for m in MODEL_ORDER]
bars = ax.bar(MODEL_ORDER, inf_times, color=bar_colors, alpha=0.85, edgecolor="black")
for bar, val in zip(bars, inf_times):
    ax.text(bar.get_x() + bar.get_width() / 2., bar.get_height() + 0.5,
            f"{val:.1f} ms", ha="center", va="bottom", fontsize=9)
ax.set_ylabel("Inference Time (ms)", fontsize=12)
ax.set_title("Inference Time Comparison — 30,000 Records", fontsize=13, fontweight="bold")
ax.set_xticklabels(MODEL_ORDER, rotation=15, ha="right")
ax.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "inference_latency_comparison_corrected_30k.png"), dpi=120)
plt.close()
print("[9d] inference_latency_comparison_corrected_30k.png saved")


# ─────────────────────────────────────────────
# STEP 10 — PRINT FINAL TABLES TO CONSOLE
# ─────────────────────────────────────────────
sep("STEP 10 — FINAL RESULTS TABLES")

print("\n\n=== OVERALL COMPARISON TABLE (Corrected 30K Test Set) ===\n")
display_cols = ["Model", "Type", "Selected Weight", "Accuracy",
                "Macro Precision", "Macro Recall", "Macro F1",
                "Weighted F1", "HIGH Recall", "HIGH F1", "ROC-AUC", "Inference Time (ms)"]
print(df_to_markdown_custom(df_all[display_cols]))

print("\n\n=== HIGH-CONGESTION ANALYSIS TABLE ===\n")
print(df_to_markdown_custom(df_high))

print("\n\n=== PER-CLASS METRICS ===\n")
print(df_to_markdown_custom(df_per))

print("\n\n=== HYBRID WEIGHT SELECTION (Validation Set) ===\n")
print(df_to_markdown_custom(df_weights))


# ─────────────────────────────────────────────
# STEP 11 — IDENTIFY BEST MODELS
# ─────────────────────────────────────────────
sep("STEP 11 — MODEL RANKING & CONCLUSIONS")

def best_model(df_in, metric):
    row = df_in.loc[df_in[metric].astype(float).idxmax()]
    return row["Model"], float(row[metric])

best_sa_name, best_sa_val = best_model(df_all[df_all["Type"] == "Standalone"], "Macro F1")
best_hy_name, best_hy_val = best_model(df_all[df_all["Type"] == "Hybrid"],     "Macro F1")
best_hr_name, best_hr_val = best_model(df_all, "HIGH Recall")
best_hf_name, best_hf_val = best_model(df_all, "HIGH F1")
best_acc_name, best_acc_val = best_model(df_all, "Accuracy")

print(f"\n  Best Standalone (Macro F1): {best_sa_name} = {best_sa_val}%")
print(f"  Best Hybrid    (Macro F1): {best_hy_name} = {best_hy_val}%")
print(f"  Best HIGH Recall          : {best_hr_name} = {best_hr_val}%")
print(f"  Best HIGH F1              : {best_hf_name} = {best_hf_val}%")
print(f"  Best Accuracy             : {best_acc_name} = {best_acc_val}%")

hybrid_improves = best_hy_val > best_sa_val
print(f"\n  Hybrid improves over best standalone? {'YES' if hybrid_improves else 'NO'}")
print(f"    ({best_hy_name}: {best_hy_val}% vs {best_sa_name}: {best_sa_val}%)")

# ─────────────────────────────────────────────
# STEP 12 — GENERATE MARKDOWN REPORT
# ─────────────────────────────────────────────
sep("STEP 12 — GENERATE MARKDOWN EVALUATION REPORT")

report_lines = [
    "# Hybrid Model Evaluation Report — Corrected 30K Independent Test Dataset",
    "",
    "**Dataset:** `network_traffic_test_30000_corrected.csv`  ",
    f"**Total Records:** 30,000 | LOW: 5,000 | MEDIUM: 7,000 | HIGH: 18,000  ",
    "**Evaluation Date:** Results from frozen models — no retraining performed.",
    "",
    "---",
    "",
    "## 1. Dataset Integrity Audit",
    "",
    "| Check | Result |",
    "|---|---|",
    f"| Shape | {df_test.shape} |",
    f"| Feature count | {len(FEATURE_ORDER)} |",
    f"| Missing values | {total_mv} |",
    f"| Infinite values | {inf_count} |",
    f"| Duplicate feature rows | {dup_count} |",
    f"| Feature order match | {'YES' if order_match else 'Reordered to canonical'} |",
    f"| LOW records | {dist.get('Low',0)} (expected 5,000) |",
    f"| MEDIUM records | {dist.get('Medium',0)} (expected 7,000) |",
    f"| HIGH records | {dist.get('High',0)} (expected 18,000) |",
    "",
    "---",
    "",
    "## 2. Hybrid Weight Selection (Validation Set — 75,000 Records)",
    "",
    "Weights selected by: **Macro F1 → Macro Recall → Accuracy**",
    "",
]

for hname, brow in best_weights.items():
    # find w_ keys
    wkeys = {k: v for k, v in brow.items() if k.startswith("w_")}
    report_lines.append(
        f"- **{hname}:** {', '.join(f'{k}={v:.0%}' for k,v in wkeys.items())} "
        f"| Val Macro F1 = {brow['macro_f1']}%"
    )

report_lines += [
    "",
    "---",
    "",
    "## 3. Overall Comparison Table (Corrected 30K Test Set)",
    "",
    df_to_markdown_custom(df_all[display_cols]),
    "",
    "---",
    "",
    "## 4. HIGH-Congestion Analysis (18,000 HIGH Records)",
    "",
    df_to_markdown_custom(df_high),
    "",
    "---",
    "",
    "## 5. Per-Class Metrics",
    "",
    df_to_markdown_custom(df_per),
    "",
    "---",
    "",
    "## 6. Classification Reports",
    "",
]

for mname, rpt in report_texts.items():
    report_lines += [f"### {mname}", "```", rpt, "```", ""]

report_lines += [
    "---",
    "",
    "## 7. Key Findings",
    "",
    f"- **Best Standalone (Macro F1):** {best_sa_name} = {best_sa_val}%",
    f"- **Best Hybrid (Macro F1):** {best_hy_name} = {best_hy_val}%",
    f"- **Best HIGH Recall:** {best_hr_name} = {best_hr_val}%",
    f"- **Best HIGH F1:** {best_hf_name} = {best_hf_val}%",
    f"- **Best Overall Accuracy:** {best_acc_name} = {best_acc_val}%",
    f"- **Hybrid improves over best standalone?** {'YES' if hybrid_improves else 'NO'}",
    "",
    "---",
    "",
    "## 8. Sanity Check vs Prior Failed Evaluation",
    "",
    "| Model | Previous HIGH Recall (bad dataset) | Current HIGH Recall (corrected) |",
    "|---|---|---|",
    f"| Random Forest | 0% (0/18,000) | {rf_res['HIGH Recall']}% ✓ |",
    f"| XGBoost | 0% (0/18,000) | {xgb_res['HIGH Recall']}% ✓ |",
    f"| MLP | ~100% | {mlp_res['HIGH Recall']}% |",
    "",
    "> The previous failure was caused by an artificially generated test dataset with feature ",
    "> distributions outside the training domain. The corrected dataset resolves this issue.",
    "",
    "---",
    "",
    "## 9. Scientific Boundary Disclaimer",
    "",
    "> Results apply only to the evaluated dataset and experimental environment.",
    "> No universal superiority is claimed. Hybrid improvements, if any, reflect performance",
    "> on this specific 30,000-record independent test set with the given class distribution.",
]

report_md = "\n".join(report_lines)
report_path_md = os.path.join(RESULTS_DIR, "corrected_30k_evaluation_report.md")
with open(report_path_md, "w") as f:
    f.write(report_md)
print(f"[12] corrected_30k_evaluation_report.md saved → {report_path_md}")


# ─────────────────────────────────────────────
# DONE
# ─────────────────────────────────────────────
sep("EVALUATION COMPLETE")
print(f"\nAll outputs saved to: {RESULTS_DIR}")
print("\nFiles generated:")
for fname in sorted(os.listdir(RESULTS_DIR)):
    fpath = os.path.join(RESULTS_DIR, fname)
    fsize = os.path.getsize(fpath)
    print(f"  {fname:65s}  {fsize:>10,} bytes")

print("\n✓ Done. No models were retrained. Corrected 30K evaluation complete.")
