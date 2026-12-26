"""
train_upgraded_pipeline.py
==========================
End-to-end retraining and enhancement pipeline:
1. Boundary Feature Engineering (4 targeted domain transition ratios)
2. Retrain XGBoost with Class-Balanced Sample Weights
3. Modernize MLP Architecture (PyTorch with LayerNorm, Dropout, GELU, and Class-Weighted Loss)
4. Validation-based Hybrid Ensemble Tuning
5. Comprehensive Final Evaluation against Corrected 30,000-Record Test Dataset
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
import xgboost as xgb
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from sklearn.utils.class_weight import compute_sample_weight, compute_class_weight
from sklearn.preprocessing import StandardScaler, label_binarize
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    classification_report, confusion_matrix, roc_auc_score, average_precision_score
)

warnings.filterwarnings("ignore")

# ── Paths ──────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR    = os.path.join(BASE_DIR, "data")
MODEL_DIR   = os.path.join(BASE_DIR, "model")
RESULTS_DIR = os.path.join(BASE_DIR, "results", "retrained_pipeline_v2")
os.makedirs(RESULTS_DIR, exist_ok=True)

TRAIN_CSV = os.path.join(DATA_DIR, "peak_stress_train_350000.csv")
VAL_CSV   = os.path.join(DATA_DIR, "peak_stress_validation_75000.csv")
TEST_CSV  = os.path.join(DATA_DIR, "network_traffic_test_30000_corrected.csv")

CANONICAL_20_FEATURES = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]
TARGET_COL = "congestion_level"
CLASS_NAMES = ["Low", "Medium", "High"]
CLASS_MAP = {"Low": 0, "Medium": 1, "High": 2, "LOW": 0, "MEDIUM": 1, "HIGH": 2}


def sep(text):
    print("\n" + "=" * 75)
    print(f"  {text}")
    print("=" * 75)


# ══════════════════════════════════════════════════════════════════
# 1. FEATURE ENGINEERING
# ══════════════════════════════════════════════════════════════════
def engineer_features(df):
    """
    Computes 4 boundary transition features specifically separating
    MEDIUM from HIGH congestion regimes:
    1. queue_congestion_pressure = queue_utilization_pct * queue_delay_ms
    2. drop_intensity = dropped_packets / (packet_rate_pps + 1.0)
    3. flow_density = active_flow_count / (bandwidth_mbps + 1.0)
    4. queue_pressure_index = (queue_length_packets * queue_delay_ms) / (average_packet_size_bytes + 1.0)
    """
    df_out = df[CANONICAL_20_FEATURES].copy()
    df_out["queue_congestion_pressure"] = (
        df["queue_utilization_pct"] * df["queue_delay_ms"]
    )
    df_out["drop_intensity"] = (
        df["dropped_packets"] / (df["packet_rate_pps"] + 1.0)
    )
    df_out["flow_density"] = (
        df["active_flow_count"] / (df["bandwidth_mbps"] + 1.0)
    )
    df_out["queue_pressure_index"] = (
        (df["queue_length_packets"] * df["queue_delay_ms"]) /
        (df["average_packet_size_bytes"] + 1.0)
    )
    return df_out


# ══════════════════════════════════════════════════════════════════
# 2. MODERN PYTORCH MLP ARCHITECTURE (LayerNorm + Dropout + GELU)
# ══════════════════════════════════════════════════════════════════
class ModernMLP(nn.Module):
    def __init__(self, in_features, num_classes=3, dropout_rate=0.20):
        super(ModernMLP, self).__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, 256),
            nn.LayerNorm(256),
            nn.GELU(),
            nn.Dropout(dropout_rate),

            nn.Linear(256, 128),
            nn.LayerNorm(128),
            nn.GELU(),
            nn.Dropout(dropout_rate),

            nn.Linear(128, 64),
            nn.LayerNorm(64),
            nn.GELU(),
            nn.Dropout(dropout_rate * 0.5),

            nn.Linear(64, num_classes)
        )

    def forward(self, x):
        return self.net(x)


class PyTorchMLPWrapper:
    """Scikit-learn compatible wrapper for inference and probabilities."""
    def __init__(self, model, device="cpu"):
        self.model = model
        self.device = device
        self.classes_ = np.array([0, 1, 2])

    def predict_proba(self, X):
        self.model.eval()
        with torch.no_grad():
            x_tensor = torch.tensor(X, dtype=torch.float32).to(self.device)
            logits = self.model(x_tensor)
            probas = torch.softmax(logits, dim=1).cpu().numpy()
        return probas

    def predict(self, X):
        probas = self.predict_proba(X)
        return np.argmax(probas, axis=1)


# ══════════════════════════════════════════════════════════════════
# 3. METRIC COMPUTATION HELPER
# ══════════════════════════════════════════════════════════════════
def evaluate_model(y_true, y_pred, y_proba, model_name, model_type, inf_time_ms):
    acc = accuracy_score(y_true, y_pred) * 100
    mp  = precision_score(y_true, y_pred, average="macro", zero_division=0) * 100
    mr  = recall_score(y_true, y_pred, average="macro", zero_division=0) * 100
    mf1 = f1_score(y_true, y_pred, average="macro", zero_division=0) * 100
    wp  = precision_score(y_true, y_pred, average="weighted", zero_division=0) * 100
    wr  = recall_score(y_true, y_pred, average="weighted", zero_division=0) * 100
    wf1 = f1_score(y_true, y_pred, average="weighted", zero_division=0) * 100

    per_p  = precision_score(y_true, y_pred, average=None, labels=[0, 1, 2], zero_division=0) * 100
    per_r  = recall_score(y_true, y_pred, average=None, labels=[0, 1, 2], zero_division=0) * 100
    per_f1 = f1_score(y_true, y_pred, average=None, labels=[0, 1, 2], zero_division=0) * 100

    y_bin = label_binarize(y_true, classes=[0, 1, 2])
    try:
        roc_auc = roc_auc_score(y_bin, y_proba, multi_class="ovr", average="macro")
    except Exception:
        roc_auc = np.nan
    try:
        pr_auc = np.mean([average_precision_score(y_bin[:, c], y_proba[:, c]) for c in range(3)])
    except Exception:
        pr_auc = np.nan

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2])
    total_high   = int(np.sum(y_true == 2))
    correct_high = int(cm[2, 2])
    high_as_med  = int(cm[2, 1])
    high_as_low  = int(cm[2, 0])

    return {
        "Model": model_name,
        "Type": model_type,
        "Accuracy": round(acc, 4),
        "Macro Precision": round(mp, 4),
        "Macro Recall": round(mr, 4),
        "Macro F1": round(mf1, 4),
        "Weighted Precision": round(wp, 4),
        "Weighted Recall": round(wr, 4),
        "Weighted F1": round(wf1, 4),
        "Low Precision": round(per_p[0], 4),
        "Low Recall": round(per_r[0], 4),
        "Low F1": round(per_f1[0], 4),
        "Medium Precision": round(per_p[1], 4),
        "Medium Recall": round(per_r[1], 4),
        "MEDIUM Recall": round(per_r[1], 4),
        "Medium F1": round(per_f1[1], 4),
        "HIGH Precision": round(per_p[2], 4),
        "HIGH Recall": round(per_r[2], 4),
        "HIGH F1": round(per_f1[2], 4),
        "ROC-AUC": round(roc_auc, 6),
        "PR-AUC": round(pr_auc, 6),
        "Inference (ms)": round(inf_time_ms, 2),
        "Total HIGH": total_high,
        "Correct HIGH": correct_high,
        "HIGH as MEDIUM": high_as_med,
        "HIGH as LOW": high_as_low,
        "_cm": cm,
        "_y_pred": y_pred,
        "_y_proba": y_proba,
    }


def main():
    start_total = time.time()

    # ══════════════════════════════════════════════════════════════════
    # LOAD DATASETS & APPLY BOUNDARY FEATURE ENGINEERING
    # ══════════════════════════════════════════════════════════════════
    sep("STEP 1: Load Datasets & Apply Boundary Feature Engineering")

    print(f"Loading training data: {TRAIN_CSV} ...")
    df_train = pd.read_csv(TRAIN_CSV)
    print(f"Loading validation data: {VAL_CSV} ...")
    df_val = pd.read_csv(VAL_CSV)
    print(f"Loading corrected test data: {TEST_CSV} ...")
    df_test = pd.read_csv(TEST_CSV)

    encode_y = lambda s: CLASS_MAP[s] if s in CLASS_MAP else CLASS_MAP[s.capitalize()]
    y_train = np.array([encode_y(s) for s in df_train[TARGET_COL].values])
    y_val   = np.array([encode_y(s) for s in df_val[TARGET_COL].values])
    y_test  = np.array([encode_y(s) for s in df_test[TARGET_COL].values])

    print("\nEngineering boundary transition features on Train, Validation, and Test ...")
    X_train_df = engineer_features(df_train)
    X_val_df   = engineer_features(df_val)
    X_test_df  = engineer_features(df_test)

    feature_names = list(X_train_df.columns)
    print(f"Engineered feature set ({len(feature_names)} features):")
    for idx, fn in enumerate(feature_names):
        print(f"  {idx+1:2d}. {fn}")

    X_train_raw = X_train_df.values.astype(np.float64)
    X_val_raw   = X_val_df.values.astype(np.float64)
    X_test_raw  = X_test_df.values.astype(np.float64)

    # Fit StandardScaler only on X_train_raw
    print("\nFitting StandardScaler strictly on training set ...")
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train_raw)
    X_val_scaled   = scaler.transform(X_val_raw)
    X_test_scaled  = scaler.transform(X_test_raw)

    scaler_path = os.path.join(MODEL_DIR, "scaler_v2.pkl")
    with open(scaler_path, "wb") as f:
        pickle.dump(scaler, f)
    print(f"✓ Saved updated scaler to {scaler_path}")

    # ══════════════════════════════════════════════════════════════════
    # RETRAIN XGBOOST WITH CLASS-BALANCED SAMPLE WEIGHTS
    # ══════════════════════════════════════════════════════════════════
    sep("STEP 2: Retrain XGBoost with Class-Balanced Weights & Engineered Features")

    print("Computing class-balanced sample weights for 350,000 training records ...")
    sample_weights = compute_sample_weight("balanced", y_train)
    classes, counts = np.unique(y_train, return_counts=True)
    for c, cnt in zip(classes, counts):
        w = sample_weights[y_train == c][0]
        print(f"  Class {CLASS_NAMES[c]:<6}: {cnt:>6,} samples | weight = {w:.4f}")

    xgb_upgraded_path = os.path.join(MODEL_DIR, "xgboost_upgraded.pkl")
    if os.path.exists(xgb_upgraded_path):
        print(f"\nLoading existing trained upgraded XGBoost from {xgb_upgraded_path} ...")
        with open(xgb_upgraded_path, "rb") as f:
            xgb_upgraded = pickle.load(f)
        print("✓ Loaded upgraded XGBoost model.")
    else:
        print("\nTraining upgraded XGBoost Classifier ...")
        t0 = time.time()
        xgb_upgraded = xgb.XGBClassifier(
            n_estimators=350,
            max_depth=6,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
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
        xgb_upgraded.fit(X_train_raw, y_train, sample_weight=sample_weights)
        xgb_train_time = time.time() - t0
        print(f"✓ Upgraded XGBoost trained in {xgb_train_time:.1f}s")

        with open(xgb_upgraded_path, "wb") as f:
            pickle.dump(xgb_upgraded, f)
        print(f"✓ Saved upgraded XGBoost to {xgb_upgraded_path}")

    # ══════════════════════════════════════════════════════════════════
    # TRAIN MODERN MLP ARCHITECTURE (LayerNorm + Dropout + Class-Weighted Loss)
    # ══════════════════════════════════════════════════════════════════
    sep("STEP 3: Train Modern PyTorch MLP (LayerNorm + Dropout + GELU)")

    device = torch.device("cpu")
    print(f"PyTorch training device: {device}")

    # Compute class weights for loss function
    cw_values = compute_class_weight("balanced", classes=np.array([0, 1, 2]), y=y_train)
    cw_tensor = torch.tensor(cw_values, dtype=torch.float32).to(device)
    print(f"Balanced Loss Weights: { {CLASS_NAMES[i]: round(cw_values[i], 4) for i in range(3)} }")

    train_tensor_x = torch.tensor(X_train_scaled, dtype=torch.float32)
    train_tensor_y = torch.tensor(y_train, dtype=torch.long)
    val_tensor_x   = torch.tensor(X_val_scaled, dtype=torch.float32)
    val_tensor_y   = torch.tensor(y_val, dtype=torch.long)

    train_dataset = TensorDataset(train_tensor_x, train_tensor_y)
    val_dataset   = TensorDataset(val_tensor_x, val_tensor_y)

    batch_size = 1024
    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True, drop_last=False)
    val_loader   = DataLoader(val_dataset, batch_size=batch_size * 2, shuffle=False)

    in_dim = X_train_scaled.shape[1]
    mlp_model = ModernMLP(in_features=in_dim, num_classes=3, dropout_rate=0.20).to(device)

    criterion = nn.CrossEntropyLoss(weight=cw_tensor)
    optimizer = torch.optim.AdamW(mlp_model.parameters(), lr=0.0015, weight_decay=1e-3)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min", factor=0.5, patience=2)

    max_epochs = 35
    patience = 6
    best_val_loss = float("inf")
    patience_counter = 0
    best_weights_path = os.path.join(MODEL_DIR, "mlp_upgraded_best.pt")

    if os.path.exists(best_weights_path):
        print(f"\nLoading existing trained Modern MLP checkpoint from {best_weights_path} ...")
        mlp_model.load_state_dict(torch.load(best_weights_path, map_location=device))
        print("✓ Loaded Modern MLP checkpoint.")
    else:
        print(f"\nBeginning training (max {max_epochs} epochs, batch_size={batch_size}) ...")
        t0 = time.time()
        for epoch in range(1, max_epochs + 1):
            mlp_model.train()
            running_loss = 0.0
            for bx, by in train_loader:
                bx, by = bx.to(device), by.to(device)
                optimizer.zero_grad()
                logits = mlp_model(bx)
                loss = criterion(logits, by)
                loss.backward()
                optimizer.step()
                running_loss += loss.item() * bx.size(0)

            train_loss = running_loss / len(train_dataset)

            # Validation pass
            mlp_model.eval()
            val_loss = 0.0
            val_correct = 0
            with torch.no_grad():
                for bx, by in val_loader:
                    bx, by = bx.to(device), by.to(device)
                    logits = mlp_model(bx)
                    loss = criterion(logits, by)
                    val_loss += loss.item() * bx.size(0)
                    preds = torch.argmax(logits, dim=1)
                    val_correct += (preds == by).sum().item()

            val_loss = val_loss / len(val_dataset)
            val_acc  = (val_correct / len(val_dataset)) * 100
            scheduler.step(val_loss)

            if val_loss < best_val_loss:
                best_val_loss = val_loss
                patience_counter = 0
                torch.save(mlp_model.state_dict(), best_weights_path)
                mark = "★ BEST"
            else:
                patience_counter += 1
                mark = f"patience={patience_counter}/{patience}"

            if epoch % 5 == 0 or epoch == 1 or mark.startswith("★"):
                print(f"  Epoch {epoch:2d}/{max_epochs} | Train Loss: {train_loss:.4f} | "
                      f"Val Loss: {val_loss:.4f} | Val Acc: {val_acc:.2f}% | {mark}")

            if patience_counter >= patience:
                print(f"\nEarly stopping triggered at epoch {epoch}.")
                break

        mlp_train_time = time.time() - t0
        print(f"✓ Modern MLP trained in {mlp_train_time:.1f}s")

    # Load best checkpoint into wrapper
    mlp_model.load_state_dict(torch.load(best_weights_path))
    mlp_upgraded = PyTorchMLPWrapper(mlp_model, device=device)

    mlp_upgraded_path = os.path.join(MODEL_DIR, "mlp_upgraded_wrapper.pkl")
    with open(mlp_upgraded_path, "wb") as f:
        pickle.dump(mlp_upgraded, f)
    print(f"✓ Saved Modern MLP wrapper to {mlp_upgraded_path}")

    # ══════════════════════════════════════════════════════════════════
    # VALIDATION HYBRID WEIGHT SELECTION
    # ══════════════════════════════════════════════════════════════════
    sep("STEP 4: Hybrid Weight Selection on Validation Set (75K)")

    print("Computing validation probabilities ...")
    val_p_xgb = xgb_upgraded.predict_proba(X_val_raw)
    val_p_mlp = mlp_upgraded.predict_proba(X_val_scaled)

    weights_to_test = [
        (0.50, 0.50), (0.60, 0.40), (0.40, 0.60),
        (0.70, 0.30), (0.30, 0.70), (0.80, 0.20), (0.20, 0.80)
    ]

    val_records = []
    print(f"\n{'W_XGB':>8} {'W_MLP':>8} {'Accuracy':>10} {'Macro F1':>10} {'MED Recall':>12} {'HIGH Recall':>12}")
    print("-" * 65)

    best_val_f1 = -1
    best_weight = (0.70, 0.30)

    for w_x, w_m in weights_to_test:
        fused = w_x * val_p_xgb + w_m * val_p_mlp
        preds = np.argmax(fused, axis=1)
        acc = accuracy_score(y_val, preds) * 100
        mf1 = f1_score(y_val, preds, average="macro", zero_division=0) * 100
        per_r = recall_score(y_val, preds, average=None, labels=[0, 1, 2], zero_division=0) * 100
        val_records.append({
            "w_xgb": w_x, "w_mlp": w_m, "accuracy": round(acc, 4),
            "macro_f1": round(mf1, 4), "med_recall": round(per_r[1], 4),
            "high_recall": round(per_r[2], 4)
        })
        print(f"  {w_x:>6.2f} {w_m:>8.2f} {acc:>10.4f}% {mf1:>10.4f}% {per_r[1]:>11.4f}% {per_r[2]:>11.4f}%")
        if mf1 > best_val_f1:
            best_val_f1 = mf1
            best_weight = (w_x, w_m)

    print(f"\n→ Selected Frozen Hybrid Weight: XGB={best_weight[0]:.0%} / MLP={best_weight[1]:.0%} (Val Macro F1 = {best_val_f1:.4f}%)")

    # ══════════════════════════════════════════════════════════════════
    # FINAL EVALUATION ON CORRECTED 30,000-RECORD TEST DATASET
    # ══════════════════════════════════════════════════════════════════
    sep("STEP 5: Final Evaluation on Corrected 30K Test Set (Comparison vs Baseline)")

    # Load baseline frozen models for exact side-by-side comparison
    with open(os.path.join(MODEL_DIR, "xgboost_model.pkl"), "rb") as f:
        xgb_baseline = pickle.load(f)
    with open(os.path.join(MODEL_DIR, "mlp_model.pkl"), "rb") as f:
        mlp_baseline = pickle.load(f)
    with open(os.path.join(MODEL_DIR, "scaler.pkl"), "rb") as f:
        scaler_baseline = pickle.load(f)

    # 20-feature raw & scaled for baseline models
    X_test_canonical = df_test[CANONICAL_20_FEATURES].values.astype(np.float64)
    X_test_scaled_base = scaler_baseline.transform(X_test_canonical)

    eval_results = []

    # 1. Baseline Standalone XGBoost
    t0 = time.perf_counter()
    p_xgb_base = xgb_baseline.predict_proba(X_test_canonical)
    xgb_base_inf = (time.perf_counter() - t0) * 1000
    y_xgb_base = np.argmax(p_xgb_base, axis=1)
    eval_results.append(evaluate_model(
        y_test, y_xgb_base, p_xgb_base, "Baseline XGBoost", "Standalone (20 feat, unweighted)", xgb_base_inf
    ))

    # 2. Upgraded Standalone XGBoost
    t0 = time.perf_counter()
    p_xgb_upg = xgb_upgraded.predict_proba(X_test_raw)
    xgb_upg_inf = (time.perf_counter() - t0) * 1000
    y_xgb_upg = np.argmax(p_xgb_upg, axis=1)
    eval_results.append(evaluate_model(
        y_test, y_xgb_upg, p_xgb_upg, "Upgraded XGBoost", "Standalone (24 feat + balanced weights)", xgb_upg_inf
    ))

    # 3. Baseline Standalone MLP
    t0 = time.perf_counter()
    p_mlp_base = mlp_baseline.predict_proba(X_test_scaled_base)
    mlp_base_inf = (time.perf_counter() - t0) * 1000
    y_mlp_base = np.argmax(p_mlp_base, axis=1)
    eval_results.append(evaluate_model(
        y_test, y_mlp_base, p_mlp_base, "Baseline MLP", "Standalone (sklearn (128,64,32))", mlp_base_inf
    ))

    # 4. Upgraded Standalone Modern MLP
    t0 = time.perf_counter()
    p_mlp_upg = mlp_upgraded.predict_proba(X_test_scaled)
    mlp_upg_inf = (time.perf_counter() - t0) * 1000
    y_mlp_upg = np.argmax(p_mlp_upg, axis=1)
    eval_results.append(evaluate_model(
        y_test, y_mlp_upg, p_mlp_upg, "Upgraded Modern MLP", "Standalone (PyTorch LayerNorm+Dropout+GELU)", mlp_upg_inf
    ))

    # 5. Baseline Hybrid (70% XGB + 30% MLP)
    t0 = time.perf_counter()
    p_hyb_base = 0.70 * p_xgb_base + 0.30 * p_mlp_base
    hyb_base_inf = (time.perf_counter() - t0) * 1000
    y_hyb_base = np.argmax(p_hyb_base, axis=1)
    eval_results.append(evaluate_model(
        y_test, y_hyb_base, p_hyb_base, "Baseline Hybrid", "Hybrid (70% Base XGB + 30% Base MLP)", hyb_base_inf
    ))

    # 6. Upgraded Hybrid (Selected optimal weights)
    w_xgb_best, w_mlp_best = best_weight
    t0 = time.perf_counter()
    p_hyb_upg = w_xgb_best * p_xgb_upg + w_mlp_best * p_mlp_upg
    hyb_upg_inf = (time.perf_counter() - t0) * 1000
    y_hyb_upg = np.argmax(p_hyb_upg, axis=1)
    eval_results.append(evaluate_model(
        y_test, y_hyb_upg, p_hyb_upg, "Upgraded Hybrid",
        f"Hybrid ({w_xgb_best:.0%} Upg XGB + {w_mlp_best:.0%} Upg MLP)", hyb_upg_inf
    ))

    df_eval = pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("_")} for r in eval_results])

    print("\n" + "=" * 105)
    print("FINAL COMPARISON TABLE (Independent 30,000-Record Test Dataset)")
    print("=" * 105)
    cols_display = ["Model", "Type", "Accuracy", "Macro F1", "MEDIUM Recall", "HIGH Recall", "HIGH F1", "ROC-AUC", "Inference (ms)"]
    print(df_eval[cols_display].to_string(index=False))

    # ══════════════════════════════════════════════════════════════════
    # SAVE ARTIFACTS, CSVs, REPORTS & CHARTS
    # ══════════════════════════════════════════════════════════════════
    sep("STEP 6: Generate Charts & Save Output Files")

    # Save CSVs
    df_eval.to_csv(os.path.join(RESULTS_DIR, "upgraded_model_comparison.csv"), index=False)
    pd.DataFrame(val_records).to_csv(os.path.join(RESULTS_DIR, "upgraded_val_weight_search.csv"), index=False)

    # Save JSON metrics
    metrics_json = {r["Model"]: {k: v for k, v in r.items() if not k.startswith("_")} for r in eval_results}
    with open(os.path.join(RESULTS_DIR, "upgraded_metrics.json"), "w") as f:
        json.dump(metrics_json, f, indent=2)

    # Save classification reports text
    report_path = os.path.join(RESULTS_DIR, "classification_reports_upgraded.txt")
    with open(report_path, "w") as f:
        for r in eval_results:
            f.write(f"\n{'='*70}\n{r['Model']} ({r['Type']})\n{'='*70}\n")
            f.write(classification_report(y_test, r["_y_pred"], target_names=CLASS_NAMES, digits=4, zero_division=0))
            f.write("\nConfusion Matrix:\n")
            f.write(np.array2string(r["_cm"], separator=", "))
            f.write("\n\n")

    # ── Chart 1: Grouped Bar Chart (Baseline vs Upgraded) ──
    fig, ax = plt.subplots(figsize=(14, 6))
    models = [r["Model"] for r in eval_results]
    accs   = [r["Accuracy"] for r in eval_results]
    mf1s   = [r["Macro F1"] for r in eval_results]
    med_rs = [r["Medium Recall"] for r in eval_results]
    high_rs= [r["HIGH Recall"] for r in eval_results]

    x = np.arange(len(models))
    w = 0.20
    b1 = ax.bar(x - 1.5*w, accs,   w, label="Accuracy", color="#2196F3", alpha=0.90)
    b2 = ax.bar(x - 0.5*w, mf1s,   w, label="Macro F1", color="#4CAF50", alpha=0.90)
    b3 = ax.bar(x + 0.5*w, med_rs, w, label="MEDIUM Recall", color="#FF9800", alpha=0.90)
    b4 = ax.bar(x + 1.5*w, high_rs,w, label="HIGH Recall", color="#E91E63", alpha=0.90)

    for bars in [b1, b2, b3, b4]:
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., h + 0.3,
                    f"{h:.1f}", ha="center", va="bottom", fontsize=7, rotation=35)

    ax.set_xticks(x)
    ax.set_xticklabels(models, rotation=20, ha="right", fontsize=9)
    ax.set_ylabel("Metric Score (%)", fontsize=11)
    ax.set_ylim(80, 105)
    ax.set_title("Performance Comparison: Baseline vs Retrained & Upgraded Pipeline\n(30,000 Independent Records)",
                 fontsize=13, fontweight="bold")
    ax.legend(loc="lower right")
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    chart1_path = os.path.join(RESULTS_DIR, "baseline_vs_upgraded_comparison.png")
    plt.savefig(chart1_path, dpi=150)
    plt.close()
    print(f"✓ Saved {chart1_path}")

    # ── Chart 2: Confusion Matrices (Composite 2x3 Grid) ──
    fig, axes = plt.subplots(2, 3, figsize=(18, 11))
    fig.suptitle("Confusion Matrices: Baseline vs Upgraded Models (Corrected 30K Test Set)",
                 fontsize=15, fontweight="bold")
    for ax, r in zip(axes.flatten(), eval_results):
        cm = r["_cm"]
        im = ax.imshow(cm, cmap="Blues", interpolation="nearest")
        ax.set_title(f"{r['Model']}\nAcc: {r['Accuracy']:.2f}% | Macro F1: {r['Macro F1']:.2f}%",
                     fontsize=11, fontweight="bold")
        ax.set_xticks([0, 1, 2]); ax.set_xticklabels(CLASS_NAMES)
        ax.set_yticks([0, 1, 2]); ax.set_yticklabels(CLASS_NAMES)
        ax.set_xlabel("Predicted"); ax.set_ylabel("Actual")
        thresh = cm.max() * 0.6
        for i in range(3):
            for j in range(3):
                ax.text(j, i, f"{cm[i, j]:,}", ha="center", va="center",
                        fontsize=10, fontweight="bold",
                        color="white" if cm[i, j] > thresh else "black")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    chart2_path = os.path.join(RESULTS_DIR, "composite_confusion_matrices_upgraded.png")
    plt.savefig(chart2_path, dpi=150)
    plt.close()
    print(f"✓ Saved {chart2_path}")

    total_pipeline_time = time.time() - start_total
    print(f"\n✓ Upgraded Pipeline Complete in {total_pipeline_time:.1f}s total.")


if __name__ == "__main__":
    main()

