"""
eval_xgb_mlp_7030.py
====================
Standalone evaluation of XGBoost + MLP hybrid at fixed 70% / 30% weight
on the corrected 30,000-record independent test dataset.

Strict rules:
  - NO retraining — frozen models only
  - Scaler: .transform() only, never .fit()
  - Test dataset: network_traffic_test_30000_corrected.csv (final eval only)
"""

import os, sys, json, time, pickle, warnings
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

# ── Paths ──────────────────────────────────────────────────────────────────
BASE   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA   = os.path.join(BASE, "data")
MODEL  = os.path.join(BASE, "model")
OUT    = os.path.join(BASE, "results", "xgb_mlp_7030_eval")
os.makedirs(OUT, exist_ok=True)

TEST_CSV  = os.path.join(DATA, "network_traffic_test_30000_corrected.csv")
XGB_PATH  = os.path.join(MODEL, "xgboost_model.pkl")
MLP_PATH  = os.path.join(MODEL, "mlp_model.pkl")
SCALER    = os.path.join(MODEL, "scaler.pkl")
LE_PATH   = os.path.join(MODEL, "label_encoder.json")

# ── Fixed hybrid weight ────────────────────────────────────────────────────
W_XGB = 0.70
W_MLP = 0.30

# ── Canonical feature order ────────────────────────────────────────────────
FEATURES = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]
TARGET  = "congestion_level"
CLASSES = ["Low", "Medium", "High"]   # 0, 1, 2

def sep(title=""):
    print("\n" + "=" * 65)
    if title: print(f"  {title}"); print("=" * 65)

# ══════════════════════════════════════════════════════════════════
# 1. LOAD & AUDIT TEST DATASET
# ══════════════════════════════════════════════════════════════════
sep("STEP 1 — Dataset Integrity Audit")

df = pd.read_csv(TEST_CSV)
print(f"Shape        : {df.shape}")
print(f"Features     : {len(FEATURES)} canonical features")
print(f"Missing vals : {df[FEATURES].isnull().sum().sum()}")
print(f"Inf values   : {np.isinf(df[FEATURES].values).sum()}")
print(f"\nClass distribution:")
dist = df[TARGET].value_counts().sort_index()
for cls in CLASSES:
    print(f"  {cls:8s}: {dist.get(cls, 0):,}")

assert df[FEATURES].isnull().sum().sum() == 0, "MISSING VALUES FOUND — aborting"
assert np.isinf(df[FEATURES].values).sum() == 0, "INFINITE VALUES FOUND — aborting"
print("\n✓ Audit passed.")

X_raw = df[FEATURES].values.astype(np.float64)
y_str = df[TARGET].values

# ══════════════════════════════════════════════════════════════════
# 2. LOAD MODELS & ENCODER
# ══════════════════════════════════════════════════════════════════
sep("STEP 2 — Load Frozen Models")

with open(XGB_PATH, "rb") as f: xgb = pickle.load(f)
with open(MLP_PATH, "rb") as f: mlp = pickle.load(f)
with open(SCALER,   "rb") as f: sc  = pickle.load(f)
with open(LE_PATH,  "r")  as f: le_raw = json.load(f)

str2int = le_raw["class_to_idx"] if "class_to_idx" in le_raw else le_raw
def encode(s):
    return str2int.get(s, str2int.get(s.capitalize()))

y_int = np.array([encode(s) for s in y_str])

print(f"XGBoost classes_ : {xgb.classes_}")
print(f"MLP     classes_ : {mlp.classes_}")
print(f"Label map        : Low=0  Medium=1  High=2")

X_scaled = sc.transform(X_raw)   # .transform() only — never .fit()

# ══════════════════════════════════════════════════════════════════
# 3. COMPUTE PROBABILITIES
# ══════════════════════════════════════════════════════════════════
sep("STEP 3 — Compute Probabilities")

t0 = time.perf_counter()
p_xgb = xgb.predict_proba(X_raw)
xgb_inf = time.perf_counter() - t0

t0 = time.perf_counter()
p_mlp = mlp.predict_proba(X_scaled)
mlp_inf = time.perf_counter() - t0

print(f"XGBoost proba shape : {p_xgb.shape}  |  inference: {xgb_inf*1000:.1f} ms")
print(f"MLP     proba shape : {p_mlp.shape}  |  inference: {mlp_inf*1000:.1f} ms")
print(f"\nSample proba check (first 3 rows):")
for i in range(3):
    print(f"  Row {i} | XGB: {p_xgb[i].round(4)}  MLP: {p_mlp[i].round(4)}")

# ══════════════════════════════════════════════════════════════════
# 4. HYBRID FUSION  —  P = 0.70 * P_XGB + 0.30 * P_MLP
# ══════════════════════════════════════════════════════════════════
sep(f"STEP 4 — Hybrid Fusion  (XGB={W_XGB:.0%} + MLP={W_MLP:.0%})")

t_fuse_start = time.perf_counter()
P_hybrid = W_XGB * p_xgb + W_MLP * p_mlp       # element-wise weighted sum
y_pred   = np.argmax(P_hybrid, axis=1)
t_fuse   = time.perf_counter() - t_fuse_start

print(f"Fusion time : {t_fuse*1000:.2f} ms")
print(f"\nSample fused proba (first 3 rows):")
for i in range(3):
    print(f"  Row {i} | Fused: {P_hybrid[i].round(4)}  → Pred: {CLASSES[y_pred[i]]}")

# ══════════════════════════════════════════════════════════════════
# 5. COMPUTE ALL METRICS
# ══════════════════════════════════════════════════════════════════
sep("STEP 5 — Full Metrics")

acc  = accuracy_score(y_int, y_pred)
mp   = precision_score(y_int, y_pred, average="macro",    zero_division=0)
mr   = recall_score(   y_int, y_pred, average="macro",    zero_division=0)
mf1  = f1_score(       y_int, y_pred, average="macro",    zero_division=0)
wp   = precision_score(y_int, y_pred, average="weighted", zero_division=0)
wr   = recall_score(   y_int, y_pred, average="weighted", zero_division=0)
wf1  = f1_score(       y_int, y_pred, average="weighted", zero_division=0)

per_p  = precision_score(y_int, y_pred, average=None, labels=[0,1,2], zero_division=0)
per_r  = recall_score(   y_int, y_pred, average=None, labels=[0,1,2], zero_division=0)
per_f1 = f1_score(       y_int, y_pred, average=None, labels=[0,1,2], zero_division=0)

# ROC-AUC
y_bin   = label_binarize(y_int, classes=[0,1,2])
roc_auc = roc_auc_score(y_bin, P_hybrid, multi_class="ovr", average="macro")

# PR-AUC (macro)
pr_aucs = [average_precision_score(y_bin[:,c], P_hybrid[:,c]) for c in range(3)]
pr_auc  = np.mean(pr_aucs)

# Confusion matrix
cm = confusion_matrix(y_int, y_pred, labels=[0,1,2])

# HIGH-class breakdown (index 2)
total_high   = int(np.sum(y_int == 2))
correct_high = int(cm[2, 2])
high_as_med  = int(cm[2, 1])
high_as_low  = int(cm[2, 0])

# ══════════════════════════════════════════════════════════════════
# 6. PRINT RESULTS
# ══════════════════════════════════════════════════════════════════
sep("RESULTS — XGBoost + MLP  (70% / 30%)")

print(f"\n  Hybrid Model     : XGBoost + MLP")
print(f"  Weight           : XGB = {W_XGB:.0%}   MLP = {W_MLP:.0%}")
print(f"  Test Dataset     : network_traffic_test_30000_corrected.csv  (n=30,000)")
print(f"  Fusion Time      : {t_fuse*1000:.2f} ms")

print(f"""
┌─────────────────────────────────────────────────────────┐
│                OVERALL PERFORMANCE                      │
├────────────────────────────┬────────────────────────────┤
│  Accuracy                  │  {acc*100:>10.4f}%             │
│  Macro Precision           │  {mp*100:>10.4f}%             │
│  Macro Recall              │  {mr*100:>10.4f}%             │
│  Macro F1-score            │  {mf1*100:>10.4f}%             │
│  Weighted Precision        │  {wp*100:>10.4f}%             │
│  Weighted Recall           │  {wr*100:>10.4f}%             │
│  Weighted F1-score         │  {wf1*100:>10.4f}%             │
│  ROC-AUC (OvR, macro)      │  {roc_auc:>10.6f}              │
│  PR-AUC  (macro)           │  {pr_auc:>10.6f}              │
└────────────────────────────┴────────────────────────────┘
""")

print("  PER-CLASS METRICS:")
print(f"  {'Class':<10} {'Precision':>12} {'Recall':>12} {'F1-score':>12}")
print(f"  {'-'*48}")
for i, cls in enumerate(CLASSES):
    print(f"  {cls:<10} {per_p[i]*100:>11.4f}% {per_r[i]*100:>11.4f}% {per_f1[i]*100:>11.4f}%")

print(f"""
  HIGH-CONGESTION ANALYSIS (18,000 HIGH records):
  ┌────────────────────────────────────────────────────┐
  │  Total actual HIGH records   : {total_high:>6,}             │
  │  Correctly detected (HIGH→HIGH) : {correct_high:>6,}          │
  │  Misclassified as MEDIUM     : {high_as_med:>6,}             │
  │  Misclassified as LOW        : {high_as_low:>6,}             │
  │                                                    │
  │  HIGH Precision              : {per_p[2]*100:>8.4f}%           │
  │  HIGH Recall                 : {per_r[2]*100:>8.4f}%           │
  │  HIGH F1-score               : {per_f1[2]*100:>8.4f}%           │
  └────────────────────────────────────────────────────┘
""")

print("  CONFUSION MATRIX (rows=Actual, cols=Predicted):")
print(f"  {'':12} {'Pred Low':>10} {'Pred Med':>10} {'Pred High':>10}")
for i, cls in enumerate(CLASSES):
    print(f"  {'Act '+cls:<12} {cm[i,0]:>10,} {cm[i,1]:>10,} {cm[i,2]:>10,}")

print(f"\n  SKLEARN CLASSIFICATION REPORT:")
print(classification_report(y_int, y_pred, target_names=CLASSES, digits=4, zero_division=0))

# ══════════════════════════════════════════════════════════════════
# 7. SAVE OUTPUTS
# ══════════════════════════════════════════════════════════════════
sep("STEP 7 — Save Outputs")

# Metrics dict
metrics = {
    "model":           "XGBoost + MLP",
    "weight_xgb":      W_XGB,
    "weight_mlp":      W_MLP,
    "test_dataset":    "network_traffic_test_30000_corrected.csv",
    "n_samples":       30000,
    "fusion_time_ms":  round(t_fuse * 1000, 3),
    "accuracy":        round(acc  * 100, 4),
    "macro_precision": round(mp   * 100, 4),
    "macro_recall":    round(mr   * 100, 4),
    "macro_f1":        round(mf1  * 100, 4),
    "weighted_precision": round(wp  * 100, 4),
    "weighted_recall":    round(wr  * 100, 4),
    "weighted_f1":        round(wf1 * 100, 4),
    "roc_auc":         round(roc_auc, 6),
    "pr_auc":          round(pr_auc,  6),
    "per_class": {
        cls: {
            "precision": round(per_p[i]  * 100, 4),
            "recall":    round(per_r[i]  * 100, 4),
            "f1":        round(per_f1[i] * 100, 4),
        }
        for i, cls in enumerate(CLASSES)
    },
    "high_analysis": {
        "total_high":   total_high,
        "correct_high": correct_high,
        "high_as_medium": high_as_med,
        "high_as_low":    high_as_low,
        "high_precision": round(per_p[2]  * 100, 4),
        "high_recall":    round(per_r[2]  * 100, 4),
        "high_f1":        round(per_f1[2] * 100, 4),
    },
    "confusion_matrix": cm.tolist(),
}

with open(os.path.join(OUT, "xgb_mlp_7030_metrics.json"), "w") as f:
    json.dump(metrics, f, indent=2)
print("[7a] xgb_mlp_7030_metrics.json saved")

# CSV
df_csv = pd.DataFrame([{k: v for k, v in metrics.items()
                         if k not in ("per_class", "high_analysis", "confusion_matrix")}])
df_csv.to_csv(os.path.join(OUT, "xgb_mlp_7030_metrics.csv"), index=False)
print("[7b] xgb_mlp_7030_metrics.csv saved")

# Classification report txt
with open(os.path.join(OUT, "xgb_mlp_7030_classification_report.txt"), "w") as f:
    f.write(f"XGBoost + MLP  (XGB=70%  MLP=30%)\n")
    f.write(f"Test Dataset: network_traffic_test_30000_corrected.csv  (n=30,000)\n\n")
    f.write(classification_report(y_int, y_pred, target_names=CLASSES, digits=4, zero_division=0))
print("[7c] classification report txt saved")

# ── Confusion matrix heatmap ───────────────────────────────────────
fig, ax = plt.subplots(figsize=(7, 6))
im = ax.imshow(cm, cmap="Blues", interpolation="nearest")
ax.set_title("XGBoost + MLP  (70% / 30%)\nConfusion Matrix — Corrected 30K Test Set",
             fontsize=13, fontweight="bold", pad=12)
ax.set_xlabel("Predicted Label", fontsize=11)
ax.set_ylabel("Actual Label", fontsize=11)
ax.set_xticks([0, 1, 2]); ax.set_xticklabels(CLASSES)
ax.set_yticks([0, 1, 2]); ax.set_yticklabels(CLASSES)
fig.colorbar(im, ax=ax)
thresh = cm.max() * 0.6
for i in range(3):
    for j in range(3):
        ax.text(j, i, f"{cm[i,j]:,}", ha="center", va="center",
                fontsize=12, fontweight="bold",
                color="white" if cm[i,j] > thresh else "black")
plt.tight_layout()
plt.savefig(os.path.join(OUT, "xgb_mlp_7030_confusion_matrix.png"), dpi=150)
plt.close()
print("[7d] confusion matrix PNG saved")

# ── Probability distribution for HIGH-class samples ───────────────
high_mask    = (y_int == 2)
p_high_xgb  = p_xgb[high_mask, 2]
p_high_mlp  = p_mlp[high_mask, 2]
p_high_fused = P_hybrid[high_mask, 2]

fig, axes = plt.subplots(1, 3, figsize=(15, 5))
fig.suptitle("HIGH-Class Probability Distributions for Actual HIGH Records\n"
             "XGBoost + MLP (70%/30%)  —  Corrected 30K Test Set",
             fontsize=13, fontweight="bold")
for ax, proba, label, color in zip(
    axes,
    [p_high_xgb, p_high_mlp, p_high_fused],
    ["XGBoost P(HIGH)", "MLP P(HIGH)", "Fused P(HIGH)  70/30"],
    ["#4CAF50", "#FF9800", "#9C27B0"]
):
    ax.hist(proba, bins=50, color=color, alpha=0.80, edgecolor="black", linewidth=0.5)
    ax.axvline(proba.mean(), color="red", linestyle="--", linewidth=1.5, label=f"Mean={proba.mean():.3f}")
    ax.set_title(label, fontsize=11, fontweight="bold")
    ax.set_xlabel("P(HIGH)", fontsize=10)
    ax.set_ylabel("Count", fontsize=10)
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3)

plt.tight_layout()
plt.savefig(os.path.join(OUT, "xgb_mlp_7030_high_proba_dist.png"), dpi=150)
plt.close()
print("[7e] HIGH-class probability distribution PNG saved")

# ── Per-class bar chart ────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(9, 5))
x    = np.arange(3)
w    = 0.25
c_p  = ax.bar(x - w, per_p  * 100, w, label="Precision", color="#2196F3", alpha=0.85)
c_r  = ax.bar(x,     per_r  * 100, w, label="Recall",    color="#F44336", alpha=0.85)
c_f  = ax.bar(x + w, per_f1 * 100, w, label="F1-score",  color="#4CAF50", alpha=0.85)
for bars in [c_p, c_r, c_f]:
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., h + 0.2,
                f"{h:.2f}", ha="center", va="bottom", fontsize=8)
ax.set_xticks(x); ax.set_xticklabels(CLASSES, fontsize=11)
ax.set_ylabel("Score (%)", fontsize=11)
ax.set_title("Per-Class Precision / Recall / F1\nXGBoost + MLP  (70% / 30%)  —  Corrected 30K Test",
             fontsize=12, fontweight="bold")
ax.legend(); ax.set_ylim(80, 105); ax.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "xgb_mlp_7030_per_class_metrics.png"), dpi=150)
plt.close()
print("[7f] per-class metrics PNG saved")

# ── Summary ───────────────────────────────────────────────────────
sep("DONE")
print(f"\n  Output directory: {OUT}")
print("\n  Files saved:")
for fn in sorted(os.listdir(OUT)):
    sz = os.path.getsize(os.path.join(OUT, fn))
    print(f"    {fn:<55}  {sz:>9,} bytes")

print(f"""
  ┌─────────────────── QUICK SUMMARY ─────────────────────┐
  │  Model        : XGBoost + MLP  (XGB=70%  MLP=30%)     │
  │  Accuracy     : {acc*100:.4f}%                            │
  │  Macro F1     : {mf1*100:.4f}%                            │
  │  Weighted F1  : {wf1*100:.4f}%                            │
  │  HIGH Recall  : {per_r[2]*100:.4f}%  ({correct_high:,}/{total_high:,} detected)    │
  │  HIGH F1      : {per_f1[2]*100:.4f}%                            │
  │  ROC-AUC      : {roc_auc:.6f}                            │
  │  Fusion Time  : {t_fuse*1000:.2f} ms                              │
  └────────────────────────────────────────────────────────┘
""")
print("✓ No models were retrained. Evaluation complete.")

