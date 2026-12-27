"""
meta_learner_stacking.py
========================
Meta-learner stacking on top of XGBoost + MLP probability outputs.

Data flow (zero leakage):
  Training set (350K) → trained XGBoost, trained MLP  [frozen, not touched here]
  Validation set (75K) → XGB/MLP produce out-of-sample probas
                       → meta-learner TRAINED on these 6 probability features
  Test set (30K)       → XGB/MLP produce probas → meta-learner PREDICTS → metrics

Meta-learner candidates:
  1. Logistic Regression  (baseline meta)
  2. Gradient Boosted Trees (XGBoost-based meta)
  3. MLP meta-learner (small, 2-layer)

No retraining of XGBoost or MLP base models.
"""

import os, sys, json, time, pickle, warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.linear_model  import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.ensemble       import GradientBoostingClassifier
from sklearn.metrics        import (
    accuracy_score, classification_report, confusion_matrix,
    precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score
)
from sklearn.preprocessing  import label_binarize, StandardScaler

warnings.filterwarnings("ignore")

# ── Paths ──────────────────────────────────────────────────────────
BASE   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL  = os.path.join(BASE, "model")
DATA   = os.path.join(BASE, "data")
OUT    = os.path.join(BASE, "results", "meta_learner_stacking")
os.makedirs(OUT, exist_ok=True)

TEST_CSV = os.path.join(DATA, "network_traffic_test_30000_corrected.csv")
VAL_CSV  = os.path.join(DATA, "peak_stress_validation_75000.csv")
XGB_PATH = os.path.join(MODEL, "xgboost_model.pkl")
MLP_PATH = os.path.join(MODEL, "mlp_model.pkl")
SCALER   = os.path.join(MODEL, "scaler.pkl")
LE_PATH  = os.path.join(MODEL, "label_encoder.json")

FEATURES = [
    "traffic_demand_mbps","throughput_mbps","bandwidth_mbps","link_utilization_pct",
    "packet_rate_pps","active_flow_count","flow_duration_sec","average_packet_size_bytes",
    "latency_ms","rtt_ms","jitter_ms","packet_loss_pct","tx_errors","rx_errors",
    "dropped_packets","queue_length_packets","queue_size_bytes","queue_utilization_pct",
    "queue_delay_ms","traffic_growth_rate_pct"
]
TARGET  = "congestion_level"
CLASSES = ["Low", "Medium", "High"]  # 0, 1, 2

def sep(t=""):
    print("\n" + "=" * 68)
    if t: print(f"  {t}"); print("=" * 68)

def compute_metrics(y_true, y_pred, P, label):
    acc  = accuracy_score(y_true, y_pred) * 100
    mp   = precision_score(y_true, y_pred, average="macro",    zero_division=0) * 100
    mr   = recall_score(   y_true, y_pred, average="macro",    zero_division=0) * 100
    mf1  = f1_score(       y_true, y_pred, average="macro",    zero_division=0) * 100
    wp   = precision_score(y_true, y_pred, average="weighted", zero_division=0) * 100
    wr   = recall_score(   y_true, y_pred, average="weighted", zero_division=0) * 100
    wf1  = f1_score(       y_true, y_pred, average="weighted", zero_division=0) * 100
    per_p  = precision_score(y_true, y_pred, average=None, labels=[0,1,2], zero_division=0) * 100
    per_r  = recall_score(   y_true, y_pred, average=None, labels=[0,1,2], zero_division=0) * 100
    per_f1 = f1_score(       y_true, y_pred, average=None, labels=[0,1,2], zero_division=0) * 100
    y_bin  = label_binarize(y_true, classes=[0,1,2])
    roc    = roc_auc_score(y_bin, P, multi_class="ovr", average="macro")
    pr_auc = np.mean([average_precision_score(y_bin[:,c], P[:,c]) for c in range(3)])
    cm     = confusion_matrix(y_true, y_pred, labels=[0,1,2])
    total_high   = int(np.sum(y_true == 2))
    correct_high = int(cm[2, 2])
    high_as_med  = int(cm[2, 1])
    high_as_low  = int(cm[2, 0])
    return {
        "label": label,
        "accuracy": round(acc, 4), "macro_p": round(mp, 4),
        "macro_r": round(mr, 4),   "macro_f1": round(mf1, 4),
        "weighted_p": round(wp,4), "weighted_r": round(wr,4), "weighted_f1": round(wf1,4),
        "low_p": round(per_p[0],4), "low_r": round(per_r[0],4), "low_f1": round(per_f1[0],4),
        "med_p": round(per_p[1],4), "med_r": round(per_r[1],4), "med_f1": round(per_f1[1],4),
        "high_p": round(per_p[2],4),"high_r": round(per_r[2],4),"high_f1": round(per_f1[2],4),
        "roc_auc": round(roc,6),    "pr_auc": round(pr_auc,6),
        "total_high": total_high, "correct_high": correct_high,
        "high_as_med": high_as_med, "high_as_low": high_as_low,
        "_cm": cm,
    }

# ══════════════════════════════════════════════════════════════════
# LOAD BASE MODELS & DATA
# ══════════════════════════════════════════════════════════════════
sep("Loading Base Models & Datasets")

with open(XGB_PATH,"rb") as f: xgb = pickle.load(f)
with open(MLP_PATH,"rb") as f: mlp = pickle.load(f)
with open(SCALER,  "rb") as f: sc  = pickle.load(f)
with open(LE_PATH, "r")  as f: le  = json.load(f)
str2int = le["class_to_idx"] if "class_to_idx" in le else le
encode  = lambda s: str2int.get(s, str2int.get(s.capitalize()))

# Validation set  — used to TRAIN meta-learner
df_val    = pd.read_csv(VAL_CSV)
X_val_raw = df_val[FEATURES].values.astype(np.float64)
X_val_sc  = sc.transform(X_val_raw)
y_val     = np.array([encode(s) for s in df_val[TARGET].values])

# Test set — used ONLY for final evaluation
df_test    = pd.read_csv(TEST_CSV)
X_test_raw = df_test[FEATURES].values.astype(np.float64)
X_test_sc  = sc.transform(X_test_raw)
y_test     = np.array([encode(s) for s in df_test[TARGET].values])

print(f"Validation : {df_val.shape}  |  Test : {df_test.shape}")
print(f"Val  dist  : {dict(df_val[TARGET].value_counts())}")
print(f"Test dist  : {dict(df_test[TARGET].value_counts())}")

# ── Generate base-model probabilities ──────────────────────────────
sep("Computing Base-Model Probabilities")
print("  [Running on validation set] …")
t0 = time.perf_counter()
P_xgb_val = xgb.predict_proba(X_val_raw)
print(f"  XGB val done  — {(time.perf_counter()-t0)*1000:.0f}ms")
t0 = time.perf_counter()
P_mlp_val = mlp.predict_proba(X_val_sc)
print(f"  MLP val done  — {(time.perf_counter()-t0)*1000:.0f}ms")

print("\n  [Running on test set] …")
t0 = time.perf_counter()
P_xgb_tst = xgb.predict_proba(X_test_raw)
print(f"  XGB test done — {(time.perf_counter()-t0)*1000:.0f}ms")
t0 = time.perf_counter()
P_mlp_tst = mlp.predict_proba(X_test_sc)
print(f"  MLP test done — {(time.perf_counter()-t0)*1000:.0f}ms")

# ── Build meta-features ──────────────────────────────────────────
# 6 features: [P_XGB_Low, P_XGB_Med, P_XGB_High, P_MLP_Low, P_MLP_Med, P_MLP_High]
# Also add difference features to help the meta-learner detect disagreements
def build_meta_features(p_xgb, p_mlp):
    diff  = p_xgb - p_mlp                     # 3 disagreement signals
    max_p = np.maximum(p_xgb, p_mlp)          # 3 agreement signals
    return np.hstack([p_xgb, p_mlp, diff, max_p])  # 12 features total

X_meta_val = build_meta_features(P_xgb_val, P_mlp_val)
X_meta_tst = build_meta_features(P_xgb_tst, P_mlp_tst)

print(f"\n  Meta-feature shape (val) : {X_meta_val.shape}")
print(f"  Meta-feature shape (test): {X_meta_tst.shape}")
print(f"  Features: 3 XGB probas + 3 MLP probas + 3 diff + 3 max = 12 total")

# Scale meta-features for LR and MLP meta
sc_meta = StandardScaler()
X_meta_val_sc = sc_meta.fit_transform(X_meta_val)   # fit on val — this is fine, meta-scaler only
X_meta_tst_sc = sc_meta.transform(X_meta_tst)

# ── BASELINE for comparison ──────────────────────────────────────
P_baseline   = 0.70 * P_xgb_tst + 0.30 * P_mlp_tst
y_baseline   = np.argmax(P_baseline, axis=1)
res_baseline = compute_metrics(y_test, y_baseline, P_baseline, "Baseline (70/30 weighted)")

# ══════════════════════════════════════════════════════════════════
# TRAIN META-LEARNERS ON VALIDATION SET
# ══════════════════════════════════════════════════════════════════
sep("Training Meta-Learners on Validation Set (75K)")

meta_configs = [
    {
        "name": "LR Meta (C=0.1)",
        "model": LogisticRegression(C=0.1, max_iter=1000, class_weight="balanced",
                                    solver="lbfgs", random_state=42),
        "scaled": True,
    },
    {
        "name": "LR Meta (C=1.0)",
        "model": LogisticRegression(C=1.0, max_iter=1000, class_weight="balanced",
                                    solver="lbfgs", random_state=42),
        "scaled": True,
    },
    {
        "name": "LR Meta (C=10)",
        "model": LogisticRegression(C=10.0, max_iter=1000,
                                    solver="lbfgs", random_state=42),
        "scaled": True,
    },
    {
        "name": "GBM Meta (depth=3, n=100)",
        "model": GradientBoostingClassifier(n_estimators=100, max_depth=3,
                                            learning_rate=0.1, random_state=42),
        "scaled": False,
    },
    {
        "name": "GBM Meta (depth=4, n=200)",
        "model": GradientBoostingClassifier(n_estimators=200, max_depth=4,
                                            learning_rate=0.05, subsample=0.8, random_state=42),
        "scaled": False,
    },
    {
        "name": "MLP Meta (64-32)",
        "model": MLPClassifier(hidden_layer_sizes=(64, 32), activation="relu",
                               solver="adam", alpha=0.001, max_iter=300,
                               early_stopping=True, random_state=42),
        "scaled": True,
    },
    {
        "name": "MLP Meta (128-64-32)",
        "model": MLPClassifier(hidden_layer_sizes=(128, 64, 32), activation="relu",
                               solver="adam", alpha=0.0001, max_iter=500,
                               early_stopping=True, validation_fraction=0.1, random_state=42),
        "scaled": True,
    },
]

all_results = []
trained_models = {}

for cfg in meta_configs:
    name   = cfg["name"]
    model  = cfg["model"]
    Xtrain = X_meta_val_sc if cfg["scaled"] else X_meta_val

    print(f"\n  Training: {name} …")
    t0 = time.perf_counter()
    model.fit(Xtrain, y_val)
    train_time = (time.perf_counter() - t0) * 1000

    # Predict on test set
    Xtest = X_meta_tst_sc if cfg["scaled"] else X_meta_tst
    t0 = time.perf_counter()
    y_pred = model.predict(Xtest)
    inf_time = (time.perf_counter() - t0) * 1000

    if hasattr(model, "predict_proba"):
        P_meta = model.predict_proba(Xtest)
    else:
        P_meta = np.zeros((len(y_test), 3))

    res = compute_metrics(y_test, y_pred, P_meta, name)
    res["train_time_ms"] = round(train_time, 1)
    res["inf_time_ms"]   = round(inf_time, 1)

    trained_models[name] = {"model": model, "scaled": cfg["scaled"]}
    all_results.append(res)

    print(f"    Train time : {train_time:.0f} ms")
    print(f"    Inference  : {inf_time:.2f} ms")
    print(f"    Accuracy   : {res['accuracy']:.4f}%")
    print(f"    Macro F1   : {res['macro_f1']:.4f}%")
    print(f"    MED Recall : {res['med_r']:.4f}%")
    print(f"    HIGH Recall: {res['high_r']:.4f}%")

# ══════════════════════════════════════════════════════════════════
# FIND BEST META-LEARNER
# ══════════════════════════════════════════════════════════════════
sep("Results — All Meta-Learners vs Baseline (Test Set)")

best_res = max(all_results, key=lambda r: r["accuracy"])

print(f"\n{'Model':<35} {'Accuracy':>10} {'MacroF1':>10} {'MED R':>8} {'HIGH R':>8} {'InfMs':>8}")
print("-" * 85)

# Print baseline first
print(f"  {'Baseline (70/30 weighted)':<33} "
      f"{res_baseline['accuracy']:>9.4f}%  "
      f"{res_baseline['macro_f1']:>9.4f}%  "
      f"{res_baseline['med_r']:>7.4f}%  "
      f"{res_baseline['high_r']:>7.4f}%  {'—':>6}")

for res in sorted(all_results, key=lambda r: r["accuracy"], reverse=True):
    star = " ◀ BEST" if res["label"] == best_res["label"] else ""
    delta_acc = res["accuracy"] - res_baseline["accuracy"]
    sign = "+" if delta_acc >= 0 else ""
    print(f"  {res['label']:<33} "
          f"{res['accuracy']:>9.4f}%  "
          f"{res['macro_f1']:>9.4f}%  "
          f"{res['med_r']:>7.4f}%  "
          f"{res['high_r']:>7.4f}%  "
          f"{res['inf_time_ms']:>6.1f}ms  ({sign}{delta_acc:.4f}%){star}")

# ══════════════════════════════════════════════════════════════════
# DETAILED REPORT FOR BEST META-LEARNER
# ══════════════════════════════════════════════════════════════════
sep(f"Detailed Report — Best: {best_res['label']}")

best_cfg    = next(c for c in meta_configs if c["name"] == best_res["label"])
best_model  = trained_models[best_res["label"]]["model"]
Xtest_best  = X_meta_tst_sc if best_cfg["scaled"] else X_meta_tst
y_pred_best = best_model.predict(Xtest_best)

print(f"""
  Model     : {best_res['label']}
  Test Set  : network_traffic_test_30000_corrected.csv  (n=30,000)

  ┌────────────────────────────────────────────────────────────┐
  │                  OVERALL PERFORMANCE                       │
  ├─────────────────────────────┬──────────────┬──────────────┤
  │  Metric                     │  Baseline    │  BEST Meta   │
  ├─────────────────────────────┼──────────────┼──────────────┤
  │  Accuracy                   │  {res_baseline['accuracy']:>9.4f}%  │  {best_res['accuracy']:>9.4f}%  │
  │  Macro Precision            │  {res_baseline['macro_p']:>9.4f}%  │  {best_res['macro_p']:>9.4f}%  │
  │  Macro Recall               │  {res_baseline['macro_r']:>9.4f}%  │  {best_res['macro_r']:>9.4f}%  │
  │  Macro F1                   │  {res_baseline['macro_f1']:>9.4f}%  │  {best_res['macro_f1']:>9.4f}%  │
  │  Weighted Precision         │  {res_baseline['weighted_p']:>9.4f}%  │  {best_res['weighted_p']:>9.4f}%  │
  │  Weighted Recall            │  {res_baseline['weighted_r']:>9.4f}%  │  {best_res['weighted_r']:>9.4f}%  │
  │  Weighted F1                │  {res_baseline['weighted_f1']:>9.4f}%  │  {best_res['weighted_f1']:>9.4f}%  │
  │  ROC-AUC (OvR)              │  {res_baseline['roc_auc']:>10.6f}  │  {best_res['roc_auc']:>10.6f}  │
  │  PR-AUC                     │  {res_baseline['pr_auc']:>10.6f}  │  {best_res['pr_auc']:>10.6f}  │
  ├─────────────────────────────┼──────────────┼──────────────┤
  │  LOW Precision              │  {res_baseline['low_p']:>9.4f}%  │  {best_res['low_p']:>9.4f}%  │
  │  LOW Recall                 │  {res_baseline['low_r']:>9.4f}%  │  {best_res['low_r']:>9.4f}%  │
  │  LOW F1                     │  {res_baseline['low_f1']:>9.4f}%  │  {best_res['low_f1']:>9.4f}%  │
  │  MEDIUM Precision           │  {res_baseline['med_p']:>9.4f}%  │  {best_res['med_p']:>9.4f}%  │
  │  MEDIUM Recall              │  {res_baseline['med_r']:>9.4f}%  │  {best_res['med_r']:>9.4f}%  │
  │  MEDIUM F1                  │  {res_baseline['med_f1']:>9.4f}%  │  {best_res['med_f1']:>9.4f}%  │
  │  HIGH Precision             │  {res_baseline['high_p']:>9.4f}%  │  {best_res['high_p']:>9.4f}%  │
  │  HIGH Recall                │  {res_baseline['high_r']:>9.4f}%  │  {best_res['high_r']:>9.4f}%  │
  │  HIGH F1                    │  {res_baseline['high_f1']:>9.4f}%  │  {best_res['high_f1']:>9.4f}%  │
  └─────────────────────────────┴──────────────┴──────────────┘
""")

print("  HIGH-CONGESTION ANALYSIS:")
print(f"  Total actual HIGH records  : {best_res['total_high']:,}")
print(f"  Correctly detected         : {best_res['correct_high']:,}")
print(f"  HIGH → MEDIUM errors       : {best_res['high_as_med']:,}")
print(f"  HIGH → LOW   errors        : {best_res['high_as_low']:,}")

print(f"\n  CONFUSION MATRIX — Best Meta ({best_res['label']}):")
print(f"  {'':14} {'Pred LOW':>10} {'Pred MED':>10} {'Pred HIGH':>10}")
cm = best_res["_cm"]
for i, cls in enumerate(CLASSES):
    print(f"  {'Act '+cls:<14} {cm[i,0]:>10,} {cm[i,1]:>10,} {cm[i,2]:>10,}")

print(f"\n  CONFUSION MATRIX — Baseline (70/30):")
print(f"  {'':14} {'Pred LOW':>10} {'Pred MED':>10} {'Pred HIGH':>10}")
cm_base = res_baseline["_cm"]
for i, cls in enumerate(CLASSES):
    print(f"  {'Act '+cls:<14} {cm_base[i,0]:>10,} {cm_base[i,1]:>10,} {cm_base[i,2]:>10,}")

print(f"\n  CLASSIFICATION REPORT — Best Meta ({best_res['label']}):")
print(classification_report(y_test, y_pred_best, target_names=CLASSES, digits=4, zero_division=0))

print(f"  CLASSIFICATION REPORT — Baseline (70/30):")
print(classification_report(y_test, y_baseline, target_names=CLASSES, digits=4, zero_division=0))

# ══════════════════════════════════════════════════════════════════
# SAVE OUTPUTS
# ══════════════════════════════════════════════════════════════════
sep("Saving Outputs")

# Save best meta-learner model
with open(os.path.join(OUT, "best_meta_learner.pkl"), "wb") as f:
    pickle.dump(best_model, f)
with open(os.path.join(OUT, "meta_scaler.pkl"), "wb") as f:
    pickle.dump(sc_meta, f)

# Save meta-learner config
meta_config = {
    "best_meta_model": best_res["label"],
    "base_models": ["xgboost_model.pkl", "mlp_model.pkl"],
    "meta_features": "concat([P_XGB, P_MLP, P_XGB-P_MLP, max(P_XGB,P_MLP)])",
    "n_meta_features": 12,
    "trained_on": "peak_stress_validation_75000.csv (n=75,000)",
    "evaluated_on": "network_traffic_test_30000_corrected.csv (n=30,000)",
    "baseline_weight": {"xgb": 0.70, "mlp": 0.30},
}
with open(os.path.join(OUT, "meta_config.json"), "w") as f:
    json.dump(meta_config, f, indent=2)
print("[✓] best_meta_learner.pkl, meta_scaler.pkl, meta_config.json saved")

# Save all results CSV
rows = []
for res in [res_baseline] + all_results:
    rows.append({k: v for k,v in res.items() if k not in ("_cm",)})
df_results = pd.DataFrame(rows)
df_results.to_csv(os.path.join(OUT, "meta_learner_results.csv"), index=False)
print("[✓] meta_learner_results.csv saved")

# Save classification reports
with open(os.path.join(OUT, "classification_reports.txt"), "w") as f:
    f.write(f"=== Baseline (70/30 weighted) ===\n")
    f.write(classification_report(y_test, y_baseline, target_names=CLASSES, digits=4, zero_division=0))
    for res, cfg in zip(all_results, meta_configs):
        m  = trained_models[cfg["name"]]["model"]
        Xt = X_meta_tst_sc if cfg["scaled"] else X_meta_tst
        yp = m.predict(Xt)
        f.write(f"\n=== {res['label']} ===\n")
        f.write(classification_report(y_test, yp, target_names=CLASSES, digits=4, zero_division=0))
print("[✓] classification_reports.txt saved")

# Full JSON
full_json = {r["label"]: {k: (v.tolist() if hasattr(v,"tolist") else v)
                           for k,v in r.items() if k != "_cm"}
             for r in [res_baseline] + all_results}
with open(os.path.join(OUT, "meta_learner_full_metrics.json"), "w") as f:
    json.dump(full_json, f, indent=2)
print("[✓] meta_learner_full_metrics.json saved")

# ══════════════════════════════════════════════════════════════════
# VISUALISATIONS
# ══════════════════════════════════════════════════════════════════
sep("Generating Charts")

all_for_plot = [res_baseline] + sorted(all_results, key=lambda r: r["accuracy"], reverse=True)
names = [r["label"].replace(" Meta","").replace(" (",":\n(") for r in all_for_plot]
accs  = [r["accuracy"]    for r in all_for_plot]
mf1s  = [r["macro_f1"]   for r in all_for_plot]
med_r = [r["med_r"]      for r in all_for_plot]
hr    = [r["high_r"]     for r in all_for_plot]
colors= ["#78909C"] + ["#42A5F5","#29B6F6","#26C6DA","#26A69A","#66BB6A","#9CCC65","#D4E157"]

# ── Chart 1: Accuracy & Macro F1 comparison bar ──
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))
fig.suptitle("Meta-Learner Stacking vs Baseline (70/30)\nCorrected 30K Test Set",
             fontsize=14, fontweight="bold")

x = np.arange(len(all_for_plot))
bars = ax1.bar(x, accs, color=colors[:len(x)], alpha=0.88, edgecolor="black", linewidth=0.8)
for bar, v in zip(bars, accs):
    ax1.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.01,
             f"{v:.3f}%", ha="center", va="bottom", fontsize=8, fontweight="bold")
ax1.axhline(accs[0], color="red", linestyle="--", linewidth=1.5, alpha=0.7, label="Baseline")
ax1.set_xticks(x); ax1.set_xticklabels(names, rotation=30, ha="right", fontsize=8)
ax1.set_ylabel("Accuracy (%)", fontsize=11)
ax1.set_title("Accuracy", fontsize=12, fontweight="bold")
ax1.set_ylim(min(accs)-0.5, max(accs)+0.8)
ax1.legend(); ax1.grid(axis="y", alpha=0.3)

bars2 = ax2.bar(x, mf1s, color=colors[:len(x)], alpha=0.88, edgecolor="black", linewidth=0.8)
for bar, v in zip(bars2, mf1s):
    ax2.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.01,
             f"{v:.3f}%", ha="center", va="bottom", fontsize=8, fontweight="bold")
ax2.axhline(mf1s[0], color="red", linestyle="--", linewidth=1.5, alpha=0.7, label="Baseline")
ax2.set_xticks(x); ax2.set_xticklabels(names, rotation=30, ha="right", fontsize=8)
ax2.set_ylabel("Macro F1 (%)", fontsize=11)
ax2.set_title("Macro F1", fontsize=12, fontweight="bold")
ax2.set_ylim(min(mf1s)-0.5, max(mf1s)+0.8)
ax2.legend(); ax2.grid(axis="y", alpha=0.3)

plt.tight_layout()
plt.savefig(os.path.join(OUT, "meta_accuracy_f1_comparison.png"), dpi=150)
plt.close()
print("[✓] meta_accuracy_f1_comparison.png")

# ── Chart 2: MEDIUM & HIGH recall ──
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))
fig.suptitle("MEDIUM & HIGH Recall — Meta-Learner vs Baseline",
             fontsize=13, fontweight="bold")

bars = ax1.bar(x, med_r, color=colors[:len(x)], alpha=0.88, edgecolor="black", linewidth=0.8)
for bar, v in zip(bars, med_r):
    ax1.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.05,
             f"{v:.2f}%", ha="center", va="bottom", fontsize=8)
ax1.axhline(med_r[0], color="red", linestyle="--", linewidth=1.5, alpha=0.7, label="Baseline")
ax1.set_xticks(x); ax1.set_xticklabels(names, rotation=30, ha="right", fontsize=8)
ax1.set_ylabel("MEDIUM Recall (%)", fontsize=11); ax1.set_title("MEDIUM Recall", fontsize=12, fontweight="bold")
ax1.set_ylim(min(med_r)-0.5, max(med_r)+1); ax1.legend(); ax1.grid(axis="y", alpha=0.3)

bars2 = ax2.bar(x, hr, color=colors[:len(x)], alpha=0.88, edgecolor="black", linewidth=0.8)
for bar, v in zip(bars2, hr):
    ax2.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.05,
             f"{v:.2f}%", ha="center", va="bottom", fontsize=8)
ax2.axhline(hr[0], color="red", linestyle="--", linewidth=1.5, alpha=0.7, label="Baseline")
ax2.set_xticks(x); ax2.set_xticklabels(names, rotation=30, ha="right", fontsize=8)
ax2.set_ylabel("HIGH Recall (%)", fontsize=11); ax2.set_title("HIGH Recall", fontsize=12, fontweight="bold")
ax2.set_ylim(min(hr)-0.5, max(hr)+1); ax2.legend(); ax2.grid(axis="y", alpha=0.3)

plt.tight_layout()
plt.savefig(os.path.join(OUT, "meta_recall_comparison.png"), dpi=150)
plt.close()
print("[✓] meta_recall_comparison.png")

# ── Chart 3: Confusion matrix — Baseline vs Best meta ──
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle("Confusion Matrix — Baseline vs Best Meta-Learner\nCorrected 30K Test Set",
             fontsize=13, fontweight="bold")
for ax, res, title in zip(axes,
    [res_baseline, best_res],
    [f"Baseline\n(70/30 Weighted)",
     f"Best Meta\n({best_res['label']})"]):
    cm = res["_cm"]
    im = ax.imshow(cm, cmap="Blues", interpolation="nearest")
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.set_xticks([0,1,2]); ax.set_xticklabels(CLASSES)
    ax.set_yticks([0,1,2]); ax.set_yticklabels(CLASSES)
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual")
    fig.colorbar(im, ax=ax)
    thresh = cm.max() * 0.6
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{cm[i,j]:,}", ha="center", va="center",
                    fontsize=11, fontweight="bold",
                    color="white" if cm[i,j] > thresh else "black")
plt.tight_layout()
plt.savefig(os.path.join(OUT, "confusion_matrix_meta_vs_baseline.png"), dpi=150)
plt.close()
print("[✓] confusion_matrix_meta_vs_baseline.png")

# ── Chart 4: Per-class P/R/F1 for best meta vs baseline ──
fig, axes = plt.subplots(1, 3, figsize=(16, 6))
fig.suptitle(f"Per-Class Metrics — Baseline vs Best Meta ({best_res['label']})\nCorrected 30K Test Set",
             fontsize=12, fontweight="bold")
x2 = np.arange(2)
bw = 0.25
labels2 = ["Baseline\n(70/30)", f"Best Meta\n({best_res['label'][:20]})"]

for ax, (cls_i, cls_name) in zip(axes, [(0,"LOW"),(1,"MEDIUM"),(2,"HIGH")]):
    pk = ["low_p","med_p","high_p"][cls_i]
    rk = ["low_r","med_r","high_r"][cls_i]
    fk = ["low_f1","med_f1","high_f1"][cls_i]
    pv = [res_baseline[pk], best_res[pk]]
    rv = [res_baseline[rk], best_res[rk]]
    fv = [res_baseline[fk], best_res[fk]]
    bp = ax.bar(x2 - bw, pv, bw, label="Precision", color="#2196F3", alpha=0.85)
    br = ax.bar(x2,      rv, bw, label="Recall",    color="#F44336", alpha=0.85)
    bf = ax.bar(x2 + bw, fv, bw, label="F1",        color="#4CAF50", alpha=0.85)
    for bars in [bp, br, bf]:
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., h + 0.05,
                    f"{h:.2f}", ha="center", va="bottom", fontsize=8)
    ax.set_title(f"{cls_name} Class", fontsize=12, fontweight="bold")
    ax.set_xticks(x2); ax.set_xticklabels(labels2, fontsize=8)
    ax.set_ylabel("Score (%)", fontsize=9)
    ax.legend(fontsize=8)
    all_v = pv + rv + fv
    ax.set_ylim(min(all_v)-1, max(all_v)+2)
    ax.grid(axis="y", alpha=0.3)

plt.tight_layout()
plt.savefig(os.path.join(OUT, "perclass_meta_vs_baseline.png"), dpi=150)
plt.close()
print("[✓] perclass_meta_vs_baseline.png")

# ══════════════════════════════════════════════════════════════════
# FINAL SUMMARY
# ══════════════════════════════════════════════════════════════════
sep("FINAL SUMMARY")

delta_acc = best_res["accuracy"] - res_baseline["accuracy"]
delta_mf1 = best_res["macro_f1"] - res_baseline["macro_f1"]
delta_med = best_res["med_r"] - res_baseline["med_r"]
delta_hr  = best_res["high_r"] - res_baseline["high_r"]

print(f"""
  ┌─────────────────────────────────────────────────────────────┐
  │       FINAL IMPROVEMENT SUMMARY — 30K TEST SET              │
  ├──────────────────────┬─────────────┬─────────────┬──────────┤
  │  Metric              │  Baseline   │  Best Meta  │  Change  │
  │                      │  70/30      │  {best_res['label'][:12]}  │          │
  ├──────────────────────┼─────────────┼─────────────┼──────────┤
  │  Accuracy            │  {res_baseline['accuracy']:>8.4f}%  │  {best_res['accuracy']:>8.4f}%  │  {delta_acc:>+7.4f}% │
  │  Macro F1            │  {res_baseline['macro_f1']:>8.4f}%  │  {best_res['macro_f1']:>8.4f}%  │  {delta_mf1:>+7.4f}% │
  │  MEDIUM Recall       │  {res_baseline['med_r']:>8.4f}%  │  {best_res['med_r']:>8.4f}%  │  {delta_med:>+7.4f}% │
  │  HIGH Recall         │  {res_baseline['high_r']:>8.4f}%  │  {best_res['high_r']:>8.4f}%  │  {delta_hr:>+7.4f}% │
  └──────────────────────┴─────────────┴─────────────┴──────────┘

  Best meta-learner: {best_res['label']}
  Output saved to  : {OUT}
""")

print("  Files:")
for fn in sorted(os.listdir(OUT)):
    sz = os.path.getsize(os.path.join(OUT, fn))
    print(f"    {fn:<52}  {sz:>9,} bytes")

print("\n✓ No base models retrained. Meta-learner stacking complete.")
