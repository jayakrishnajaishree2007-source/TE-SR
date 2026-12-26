"""
improve_xgb_mlp.py
==================
Step 1: Fine-grained weight grid search  (XGB% + MLP% = 100%)
Step 2: Per-class threshold optimisation on the validation set
Step 3: Evaluate best config on the corrected 30K test dataset

Rules:
  - NO retraining
  - Validation set  → weight selection + threshold tuning
  - Test dataset    → final evaluation only (never touched during tuning)
"""

import os, sys, json, time, pickle, warnings, itertools
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix,
    precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score
)
from sklearn.preprocessing import label_binarize

warnings.filterwarnings("ignore")

# ── Paths ──────────────────────────────────────────────────────────
BASE   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL  = os.path.join(BASE, "model")
DATA   = os.path.join(BASE, "data")
OUT    = os.path.join(BASE, "results", "xgb_mlp_improved")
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

BASELINE_W_XGB = 0.70   # original weight for comparison

def sep(t=""):
    print("\n" + "=" * 68)
    if t: print(f"  {t}"); print("=" * 68)

def metrics_dict(y_true, y_pred, P, tag=""):
    acc = accuracy_score(y_true, y_pred)
    mf1 = f1_score(y_true, y_pred, average="macro",    zero_division=0)
    mr  = recall_score(y_true, y_pred, average="macro", zero_division=0)
    wf1 = f1_score(y_true, y_pred, average="weighted",  zero_division=0)
    per_r  = recall_score(y_true, y_pred, average=None, labels=[0,1,2], zero_division=0)
    per_f1 = f1_score(y_true, y_pred, average=None,     labels=[0,1,2], zero_division=0)
    per_p  = precision_score(y_true, y_pred, average=None, labels=[0,1,2], zero_division=0)
    return {
        "tag": tag, "accuracy": acc*100, "macro_f1": mf1*100,
        "macro_recall": mr*100, "weighted_f1": wf1*100,
        "low_f1": per_f1[0]*100, "med_recall": per_r[1]*100,
        "med_f1": per_f1[1]*100, "high_recall": per_r[2]*100,
        "high_f1": per_f1[2]*100,
        "low_p": per_p[0]*100, "med_p": per_p[1]*100, "high_p": per_p[2]*100,
        "low_r": per_r[0]*100, "med_r": per_r[1]*100, "high_r": per_r[2]*100,
    }

# ══════════════════════════════════════════════════════════════════
# LOAD EVERYTHING
# ══════════════════════════════════════════════════════════════════
sep("Loading Models & Datasets")

with open(XGB_PATH,"rb") as f: xgb = pickle.load(f)
with open(MLP_PATH,"rb") as f: mlp = pickle.load(f)
with open(SCALER,  "rb") as f: sc  = pickle.load(f)
with open(LE_PATH, "r")  as f: le  = json.load(f)
str2int = le["class_to_idx"] if "class_to_idx" in le else le
encode  = lambda s: str2int.get(s, str2int.get(s.capitalize()))

# Validation set
df_val    = pd.read_csv(VAL_CSV)
X_val_raw = df_val[FEATURES].values.astype(np.float64)
X_val_sc  = sc.transform(X_val_raw)
y_val     = np.array([encode(s) for s in df_val[TARGET].values])

# Test set
df_test    = pd.read_csv(TEST_CSV)
X_test_raw = df_test[FEATURES].values.astype(np.float64)
X_test_sc  = sc.transform(X_test_raw)
y_test     = np.array([encode(s) for s in df_test[TARGET].values])

print(f"Validation : {df_val.shape}  dist={dict(df_val[TARGET].value_counts())}")
print(f"Test       : {df_test.shape}  dist={dict(df_test[TARGET].value_counts())}")

# Pre-compute probabilities
print("\nComputing probabilities …")
t0 = time.perf_counter()
P_xgb_val = xgb.predict_proba(X_val_raw);  print(f"  XGB val   done in {(time.perf_counter()-t0)*1000:.0f}ms")
t0 = time.perf_counter()
P_mlp_val = mlp.predict_proba(X_val_sc);   print(f"  MLP val   done in {(time.perf_counter()-t0)*1000:.0f}ms")
t0 = time.perf_counter()
P_xgb_tst = xgb.predict_proba(X_test_raw); print(f"  XGB test  done in {(time.perf_counter()-t0)*1000:.0f}ms")
t0 = time.perf_counter()
P_mlp_tst = mlp.predict_proba(X_test_sc);  print(f"  MLP test  done in {(time.perf_counter()-t0)*1000:.0f}ms")

# ══════════════════════════════════════════════════════════════════
# STEP 1 — FINE-GRAINED WEIGHT SEARCH (Validation Set)
# ══════════════════════════════════════════════════════════════════
sep("STEP 1 — Fine-Grained Weight Grid Search (Validation Set)")

# Try XGB weights from 0.10 to 0.90 in steps of 0.05
weight_grid = [round(w, 2) for w in np.arange(0.10, 0.96, 0.05)]
weight_rows = []

print(f"\n{'W_XGB':>7} {'W_MLP':>7} {'Accuracy':>10} {'MacroF1':>10} "
      f"{'MedRecall':>12} {'HIGHRecall':>12}")
print("-" * 65)

for w_xgb in weight_grid:
    w_mlp = round(1.0 - w_xgb, 2)
    P_fused = w_xgb * P_xgb_val + w_mlp * P_mlp_val
    y_pred  = np.argmax(P_fused, axis=1)
    m = metrics_dict(y_val, y_pred, P_fused, tag=f"XGB={w_xgb:.0%}/MLP={w_mlp:.0%}")
    weight_rows.append({"w_xgb": w_xgb, "w_mlp": w_mlp, **m})
    marker = " ◀ BASELINE" if abs(w_xgb - BASELINE_W_XGB) < 0.001 else ""
    print(f"  {w_xgb:>5.2f}  {w_mlp:>5.2f}  {m['accuracy']:>10.4f}%  "
          f"{m['macro_f1']:>9.4f}%  {m['med_recall']:>11.4f}%  "
          f"{m['high_recall']:>11.4f}%{marker}")

df_weights = pd.DataFrame(weight_rows)

# Best by accuracy
best_acc_row = df_weights.loc[df_weights["accuracy"].idxmax()]
# Best by macro F1
best_f1_row  = df_weights.loc[df_weights["macro_f1"].idxmax()]
# Best by MEDIUM recall (key bottleneck)
best_med_row = df_weights.loc[df_weights["med_recall"].idxmax()]

print(f"\n  Best by Accuracy    : w_XGB={best_acc_row.w_xgb:.2f}  "
      f"Acc={best_acc_row.accuracy:.4f}%  MacroF1={best_acc_row.macro_f1:.4f}%")
print(f"  Best by Macro F1    : w_XGB={best_f1_row.w_xgb:.2f}  "
      f"Acc={best_f1_row.accuracy:.4f}%  MacroF1={best_f1_row.macro_f1:.4f}%")
print(f"  Best by MED Recall  : w_XGB={best_med_row.w_xgb:.2f}  "
      f"MedRecall={best_med_row.med_recall:.4f}%")

# Pick the weight with highest accuracy (primary goal)
BEST_W_XGB = best_acc_row.w_xgb
BEST_W_MLP = best_acc_row.w_mlp
print(f"\n  → Selected weight for Step 2: XGB={BEST_W_XGB:.0%} / MLP={BEST_W_MLP:.0%}")

df_weights.to_csv(os.path.join(OUT, "step1_weight_grid.csv"), index=False)
print("  step1_weight_grid.csv saved")

# ══════════════════════════════════════════════════════════════════
# STEP 2 — PER-CLASS THRESHOLD OPTIMISATION (Validation Set)
# ══════════════════════════════════════════════════════════════════
sep("STEP 2 — Per-Class Threshold Optimisation (Validation Set)")

# Use best weight from Step 1
P_fused_val = BEST_W_XGB * P_xgb_val + BEST_W_MLP * P_mlp_val

print(f"\nUsing w_XGB={BEST_W_XGB:.0%} / w_MLP={BEST_W_MLP:.0%} fused probabilities on validation set")
print("\nSearching optimal thresholds …")

# Threshold search:
# Instead of argmax, classify as:
#   HIGH   if P_fused[2] >= t_high
#   LOW    if P_fused[0] >= t_low
#   MEDIUM otherwise
# This breaks the strict argmax and lets us recover MEDIUM recall.

# Grid of thresholds to try
t_high_grid = np.arange(0.30, 0.90, 0.05)
t_low_grid  = np.arange(0.30, 0.90, 0.05)
# Note: MEDIUM gets residual — no explicit threshold needed

best_thresh_acc  = -1
best_thresh_f1   = -1
best_thresh_config = None
thresh_rows = []

for t_h in t_high_grid:
    for t_l in t_low_grid:
        p_low  = P_fused_val[:, 0]
        p_high = P_fused_val[:, 2]

        y_pred = np.where(
            p_high >= t_h, 2,          # HIGH
            np.where(p_low >= t_l, 0,  # LOW
            1)                          # MEDIUM (residual)
        )
        acc = accuracy_score(y_val, y_pred) * 100
        mf1 = f1_score(y_val, y_pred, average="macro", zero_division=0) * 100
        med_r = recall_score(y_val, y_pred, average=None, labels=[0,1,2], zero_division=0)[1] * 100
        thresh_rows.append({"t_high": round(t_h,2), "t_low": round(t_l,2),
                             "accuracy": round(acc,4), "macro_f1": round(mf1,4),
                             "med_recall": round(med_r,4)})
        if acc > best_thresh_acc:
            best_thresh_acc = acc
            best_thresh_f1  = mf1
            best_thresh_config = {"t_high": round(t_h,2), "t_low": round(t_l,2),
                                   "accuracy": round(acc,4), "macro_f1": round(mf1,4),
                                   "med_recall": round(med_r,4)}

df_thresh = pd.DataFrame(thresh_rows).sort_values("accuracy", ascending=False)
print(f"\n  Top 10 threshold combinations by accuracy:")
print(f"  {'t_HIGH':>8} {'t_LOW':>8} {'Accuracy':>12} {'MacroF1':>10} {'MedRecall':>12}")
print("  " + "-" * 55)
for _, row in df_thresh.head(10).iterrows():
    marker = " ◀ BEST" if (abs(row.t_high - best_thresh_config["t_high"]) < 0.001 and
                            abs(row.t_low  - best_thresh_config["t_low"])  < 0.001) else ""
    print(f"  {row.t_high:>8.2f} {row.t_low:>8.2f} {row.accuracy:>12.4f}% "
          f"{row.macro_f1:>10.4f}% {row.med_recall:>11.4f}%{marker}")

print(f"\n  → Best threshold: t_HIGH={best_thresh_config['t_high']}  "
      f"t_LOW={best_thresh_config['t_low']}")
print(f"    Val Accuracy={best_thresh_config['accuracy']}%  "
      f"MacroF1={best_thresh_config['macro_f1']}%  "
      f"MedRecall={best_thresh_config['med_recall']}%")

df_thresh.to_csv(os.path.join(OUT, "step2_threshold_grid.csv"), index=False)
print("  step2_threshold_grid.csv saved")

# ══════════════════════════════════════════════════════════════════
# STEP 3 — EVALUATE ALL CONFIGS ON CORRECTED 30K TEST SET
# ══════════════════════════════════════════════════════════════════
sep("STEP 3 — Final Evaluation on Corrected 30K Test Set")

T_HIGH = best_thresh_config["t_high"]
T_LOW  = best_thresh_config["t_low"]

def apply_threshold_pred(P, t_high, t_low):
    return np.where(P[:,2] >= t_high, 2,
           np.where(P[:,0] >= t_low,  0, 1))

def full_eval(y_true, y_pred, P, label):
    acc = accuracy_score(y_true, y_pred) * 100
    mp  = precision_score(y_true, y_pred, average="macro",    zero_division=0) * 100
    mr  = recall_score(   y_true, y_pred, average="macro",    zero_division=0) * 100
    mf1 = f1_score(       y_true, y_pred, average="macro",    zero_division=0) * 100
    wp  = precision_score(y_true, y_pred, average="weighted", zero_division=0) * 100
    wr  = recall_score(   y_true, y_pred, average="weighted", zero_division=0) * 100
    wf1 = f1_score(       y_true, y_pred, average="weighted", zero_division=0) * 100
    per_p  = precision_score(y_true, y_pred, average=None, labels=[0,1,2], zero_division=0) * 100
    per_r  = recall_score(   y_true, y_pred, average=None, labels=[0,1,2], zero_division=0) * 100
    per_f1 = f1_score(       y_true, y_pred, average=None, labels=[0,1,2], zero_division=0) * 100
    y_bin  = label_binarize(y_true, classes=[0,1,2])
    roc    = roc_auc_score(y_bin, P, multi_class="ovr", average="macro")
    pr     = np.mean([average_precision_score(y_bin[:,c], P[:,c]) for c in range(3)])
    cm     = confusion_matrix(y_true, y_pred, labels=[0,1,2])
    return {
        "label": label, "accuracy": acc, "macro_p": mp, "macro_r": mr, "macro_f1": mf1,
        "weighted_p": wp, "weighted_r": wr, "weighted_f1": wf1,
        "low_p": per_p[0], "low_r": per_r[0], "low_f1": per_f1[0],
        "med_p": per_p[1], "med_r": per_r[1], "med_f1": per_f1[1],
        "high_p": per_p[2], "high_r": per_r[2], "high_f1": per_f1[2],
        "roc_auc": roc, "pr_auc": pr, "cm": cm,
    }

# Configuration A: Baseline (XGB=70%, MLP=30%, argmax)
P_base = 0.70 * P_xgb_tst + 0.30 * P_mlp_tst
y_base = np.argmax(P_base, axis=1)
res_A  = full_eval(y_test, y_base, P_base, f"Baseline (70/30 argmax)")

# Configuration B: Best weight only (Step 1 winner, argmax)
P_w    = BEST_W_XGB * P_xgb_tst + BEST_W_MLP * P_mlp_tst
y_w    = np.argmax(P_w, axis=1)
res_B  = full_eval(y_test, y_w, P_w,
                   f"Step1: Best weight ({BEST_W_XGB:.0%}/{BEST_W_MLP:.0%} argmax)")

# Configuration C: Best weight + best thresholds (Step 1 + Step 2)
y_wt   = apply_threshold_pred(P_w, T_HIGH, T_LOW)
res_C  = full_eval(y_test, y_wt, P_w,
                   f"Step1+2: Best weight + threshold (t_H={T_HIGH} t_L={T_LOW})")

all_res = [res_A, res_B, res_C]

# ── Print comparison ───────────────────────────────────────────────
print(f"\n{'':40} {'Baseline':>12} {'Step1':>12} {'Step1+2':>12}")
print("-" * 80)
for key, label in [
    ("accuracy",     "Accuracy"),
    ("macro_f1",     "Macro F1"),
    ("weighted_f1",  "Weighted F1"),
    ("med_r",        "MEDIUM Recall"),
    ("med_f1",       "MEDIUM F1"),
    ("high_r",       "HIGH Recall"),
    ("high_f1",      "HIGH F1"),
    ("low_f1",       "LOW F1"),
    ("roc_auc",      "ROC-AUC"),
]:
    vals = [r[key]*100 if key == "roc_auc" else r[key] for r in all_res]
    # Highlight max
    best_i = np.argmax(vals)
    row = f"  {label:<38}"
    for i, v in enumerate(vals):
        star = " ★" if i == best_i and abs(v - max(vals)) < 0.0001 else ""
        row += f"  {v:>10.4f}%{star}"
    print(row)

# ── Detailed confusion matrices ────────────────────────────────────
print("\n")
for res in all_res:
    print(f"  [{res['label']}]")
    print(f"  {'':14} {'Pred LOW':>10} {'Pred MED':>10} {'Pred HIGH':>10}")
    cm = res["cm"]
    for i, cls in enumerate(CLASSES):
        print(f"  {'Act '+cls:<14} {cm[i,0]:>10,} {cm[i,1]:>10,} {cm[i,2]:>10,}")
    print()

# ── Full classification reports ────────────────────────────────────
sep("Full Classification Reports — Test Set")
for res, y_pred in zip(all_res, [y_base, y_w, y_wt]):
    print(f"\n  [{res['label']}]")
    print(classification_report(y_test, y_pred, target_names=CLASSES, digits=4, zero_division=0))

# ── Save results ───────────────────────────────────────────────────
sep("Saving Results")

results_json = []
for res, y_pred in zip(all_res, [y_base, y_w, y_wt]):
    d = {k: (v.tolist() if hasattr(v,"tolist") else
             (round(v,4) if isinstance(v,float) else v))
         for k,v in res.items() if k != "cm"}
    d["confusion_matrix"] = res["cm"].tolist()
    results_json.append(d)

with open(os.path.join(OUT, "improved_results.json"), "w") as f:
    json.dump(results_json, f, indent=2)
print("[✓] improved_results.json")

df_res = pd.DataFrame([{k: v for k,v in r.items() if k not in ("cm",)}
                        for r in all_res])
df_res.to_csv(os.path.join(OUT, "improved_results.csv"), index=False)
print("[✓] improved_results.csv")

# ══════════════════════════════════════════════════════════════════
# VISUALISATIONS
# ══════════════════════════════════════════════════════════════════
sep("Generating Charts")

CONFIGS  = [f"Baseline\n(70/30\nargmax)",
            f"Step1\n({BEST_W_XGB:.0%}/{BEST_W_MLP:.0%}\nargmax)",
            f"Step1+2\n({BEST_W_XGB:.0%}/{BEST_W_MLP:.0%}\nt_H={T_HIGH})"]
COLORS   = ["#78909C", "#42A5F5", "#66BB6A"]

# ── Chart 1: Accuracy / Macro F1 / Weighted F1 comparison ──
fig, axes = plt.subplots(1, 3, figsize=(15, 5))
fig.suptitle("XGBoost + MLP — Improvement Steps\nCorrected 30K Test Set",
             fontsize=14, fontweight="bold")

for ax, (metric, title) in zip(axes, [
    ("accuracy",    "Accuracy (%)"),
    ("macro_f1",    "Macro F1 (%)"),
    ("high_r",      "HIGH Recall (%)"),
]):
    vals = [r[metric] for r in all_res]
    bars = ax.bar(CONFIGS, vals, color=COLORS, alpha=0.88, edgecolor="black", linewidth=0.8)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.05,
                f"{v:.3f}%", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_ylabel("Score (%)", fontsize=10)
    base_range = [min(vals) - 0.5, max(vals) + 0.8]
    ax.set_ylim(base_range)
    ax.grid(axis="y", alpha=0.3)
    ax.axhline(vals[0], color="red", linestyle="--", linewidth=1, alpha=0.5, label="Baseline")
    ax.legend(fontsize=8)

plt.tight_layout()
plt.savefig(os.path.join(OUT, "improvement_comparison.png"), dpi=150)
plt.close()
print("[✓] improvement_comparison.png")

# ── Chart 2: Per-class comparison ──
fig, axes = plt.subplots(1, 3, figsize=(16, 6))
fig.suptitle("Per-Class Precision / Recall / F1 — All 3 Configurations\nCorrected 30K Test Set",
             fontsize=13, fontweight="bold")
x  = np.arange(3)
bw = 0.25

for ax, (cls_i, cls_name) in zip(axes, [(0,"LOW"), (1,"MEDIUM"), (2,"HIGH")]):
    p_key = ["low_p","med_p","high_p"][cls_i]
    r_key = ["low_r","med_r","high_r"][cls_i]
    f_key = ["low_f1","med_f1","high_f1"][cls_i]

    p_vals = [r[p_key] for r in all_res]
    r_vals = [r[r_key] for r in all_res]
    f_vals = [r[f_key] for r in all_res]

    bp = ax.bar(x - bw, p_vals, bw, label="Precision", color="#2196F3", alpha=0.85)
    br = ax.bar(x,      r_vals, bw, label="Recall",    color="#F44336", alpha=0.85)
    bf = ax.bar(x + bw, f_vals, bw, label="F1",        color="#4CAF50", alpha=0.85)
    for bars in [bp, br, bf]:
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., h + 0.1,
                    f"{h:.1f}", ha="center", va="bottom", fontsize=7)
    ax.set_title(f"{cls_name} Class", fontsize=12, fontweight="bold")
    ax.set_xticks(x); ax.set_xticklabels(CONFIGS, fontsize=7)
    ax.set_ylabel("Score (%)", fontsize=9)
    ax.legend(fontsize=8)
    mn = min(p_vals + r_vals + f_vals) - 1
    ax.set_ylim(mn, max(p_vals + r_vals + f_vals) + 2)
    ax.grid(axis="y", alpha=0.3)

plt.tight_layout()
plt.savefig(os.path.join(OUT, "perclass_improvement.png"), dpi=150)
plt.close()
print("[✓] perclass_improvement.png")

# ── Chart 3: Confusion matrix heatmaps (3 side-by-side) ──
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
fig.suptitle("Confusion Matrices — Baseline vs Step1 vs Step1+2",
             fontsize=13, fontweight="bold")
for ax, res, cfg_title in zip(axes, all_res, CONFIGS):
    cm = res["cm"]
    im = ax.imshow(cm, cmap="Blues", interpolation="nearest")
    ax.set_title(cfg_title.replace("\n"," "), fontsize=10, fontweight="bold")
    ax.set_xticks([0,1,2]); ax.set_xticklabels(CLASSES)
    ax.set_yticks([0,1,2]); ax.set_yticklabels(CLASSES)
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual")
    fig.colorbar(im, ax=ax)
    thresh = cm.max() * 0.6
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{cm[i,j]:,}", ha="center", va="center",
                    fontsize=10, fontweight="bold",
                    color="white" if cm[i,j] > thresh else "black")
plt.tight_layout()
plt.savefig(os.path.join(OUT, "confusion_matrices_improved.png"), dpi=150)
plt.close()
print("[✓] confusion_matrices_improved.png")

# ── Chart 4: Accuracy vs Weight (Step 1 grid) ──
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle("Step 1 — Fine Weight Grid Search (Validation Set)", fontsize=13, fontweight="bold")

ax1.plot(df_weights.w_xgb, df_weights.accuracy, "o-", color="#42A5F5", linewidth=2, markersize=6)
ax1.axvline(BASELINE_W_XGB, color="red",  linestyle="--", linewidth=1.5, label="Baseline 70%")
ax1.axvline(BEST_W_XGB,     color="green",linestyle="--", linewidth=1.5, label=f"Best {BEST_W_XGB:.0%}")
ax1.set_xlabel("XGBoost Weight", fontsize=11)
ax1.set_ylabel("Validation Accuracy (%)", fontsize=11)
ax1.set_title("Accuracy vs XGBoost Weight", fontsize=11)
ax1.legend(); ax1.grid(alpha=0.3)

ax2.plot(df_weights.w_xgb, df_weights.macro_f1, "s-", color="#66BB6A", linewidth=2, markersize=6)
ax2.plot(df_weights.w_xgb, df_weights.med_recall,"^--",color="#FF9800", linewidth=1.5, markersize=5, label="MEDIUM Recall")
ax2.axvline(BASELINE_W_XGB, color="red",  linestyle="--", linewidth=1.5, label="Baseline 70%")
ax2.axvline(BEST_W_XGB,     color="green",linestyle="--", linewidth=1.5, label=f"Best {BEST_W_XGB:.0%}")
ax2.set_xlabel("XGBoost Weight", fontsize=11)
ax2.set_ylabel("Score (%)", fontsize=11)
ax2.set_title("Macro F1 & MEDIUM Recall vs Weight", fontsize=11)
ax2.legend(); ax2.grid(alpha=0.3)

plt.tight_layout()
plt.savefig(os.path.join(OUT, "step1_weight_grid_chart.png"), dpi=150)
plt.close()
print("[✓] step1_weight_grid_chart.png")

# ══════════════════════════════════════════════════════════════════
# FINAL SUMMARY
# ══════════════════════════════════════════════════════════════════
sep("FINAL SUMMARY")

def delta(a, b): return f"+{b-a:+.4f}%" if b >= a else f"{b-a:+.4f}%"

print(f"""
  ┌────────────────────────────────────────────────────────────────┐
  │            IMPROVEMENT SUMMARY — 30K TEST SET                  │
  ├────────────────────────────┬──────────────┬────────────────────┤
  │  Metric                    │  Baseline    │  Step1+2 (Best)    │
  │                            │  70/30 argmax│  {BEST_W_XGB:.0%}/{BEST_W_MLP:.0%} thresh  │
  ├────────────────────────────┼──────────────┼────────────────────┤
  │  Accuracy                  │  {res_A['accuracy']:>8.4f}%   │  {res_C['accuracy']:>8.4f}%  {delta(res_A['accuracy'],res_C['accuracy']):>8}  │
  │  Macro F1                  │  {res_A['macro_f1']:>8.4f}%   │  {res_C['macro_f1']:>8.4f}%  {delta(res_A['macro_f1'],res_C['macro_f1']):>8}  │
  │  Weighted F1               │  {res_A['weighted_f1']:>8.4f}%   │  {res_C['weighted_f1']:>8.4f}%  {delta(res_A['weighted_f1'],res_C['weighted_f1']):>8}  │
  │  MEDIUM Recall             │  {res_A['med_r']:>8.4f}%   │  {res_C['med_r']:>8.4f}%  {delta(res_A['med_r'],res_C['med_r']):>8}  │
  │  MEDIUM F1                 │  {res_A['med_f1']:>8.4f}%   │  {res_C['med_f1']:>8.4f}%  {delta(res_A['med_f1'],res_C['med_f1']):>8}  │
  │  HIGH Recall               │  {res_A['high_r']:>8.4f}%   │  {res_C['high_r']:>8.4f}%  {delta(res_A['high_r'],res_C['high_r']):>8}  │
  │  HIGH F1                   │  {res_A['high_f1']:>8.4f}%   │  {res_C['high_f1']:>8.4f}%  {delta(res_A['high_f1'],res_C['high_f1']):>8}  │
  │  ROC-AUC                   │  {res_A['roc_auc']:>8.6f}   │  {res_C['roc_auc']:>8.6f}                │
  └────────────────────────────┴──────────────┴────────────────────┘

  Best Step-1 Weight : XGB={BEST_W_XGB:.0%} / MLP={BEST_W_MLP:.0%}
  Best Thresholds    : t_HIGH={T_HIGH}  t_LOW={T_LOW}
  Output dir         : {OUT}
""")

print(f"\nFiles saved:")
for fn in sorted(os.listdir(OUT)):
    sz = os.path.getsize(os.path.join(OUT,fn))
    print(f"  {fn:<50}  {sz:>9,} bytes")

print("\n✓ No models were retrained. Done.")

