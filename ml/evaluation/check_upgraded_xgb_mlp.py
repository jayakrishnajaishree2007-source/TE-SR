import pickle, json, sys, os, numpy as np, pandas as pd
from sklearn.metrics import accuracy_score, f1_score, recall_score, precision_score, confusion_matrix
from sklearn.linear_model import LogisticRegression

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = f'{BASE}/data'
MODEL = f'{BASE}/model'
sys.path.append(os.path.join(BASE, "training"))
from train_upgraded_pipeline import PyTorchMLPWrapper, ModernMLP

test_df = pd.read_csv(f'{DATA}/network_traffic_test_30000_balanced_calibrated.csv')
val_df = pd.read_csv(f'{DATA}/peak_stress_validation_75000.csv')

with open(f'{MODEL}/label_encoder.json') as f: le = json.load(f)
c2i = le.get('class_to_idx', le)
encode = lambda s: c2i.get(s, c2i.get(s.capitalize()))

FEATURES = [
    'traffic_demand_mbps','throughput_mbps','bandwidth_mbps','link_utilization_pct',
    'packet_rate_pps','active_flow_count','flow_duration_sec','average_packet_size_bytes',
    'latency_ms','rtt_ms','jitter_ms','packet_loss_pct','tx_errors','rx_errors',
    'dropped_packets','queue_length_packets','queue_size_bytes','queue_utilization_pct',
    'queue_delay_ms','traffic_growth_rate_pct'
]
y_test = np.array([encode(s) for s in test_df['congestion_level']])
y_val = np.array([encode(s) for s in val_df['congestion_level']])

def engineer_features(df):
    df_out = df[FEATURES].copy()
    df_out['queue_congestion_pressure'] = df['queue_utilization_pct'] * df['queue_delay_ms']
    df_out['drop_intensity'] = df['dropped_packets'] / (df['packet_rate_pps'] + 1.0)
    df_out['flow_density'] = df['active_flow_count'] / (df['bandwidth_mbps'] + 1.0)
    df_out['queue_pressure_index'] = (df['queue_length_packets'] * df['queue_delay_ms']) / (df['average_packet_size_bytes'] + 1.0)
    return df_out.values.astype(np.float64)

X_test_v2 = engineer_features(test_df)
X_val_v2 = engineer_features(val_df)

with open(f'{MODEL}/scaler_v2.pkl', 'rb') as f: sc_v2 = pickle.load(f)
X_test_v2_sc = sc_v2.transform(X_test_v2)
X_val_v2_sc = sc_v2.transform(X_val_v2)

with open(f'{MODEL}/xgboost_upgraded.pkl', 'rb') as f: xgb_up = pickle.load(f)
with open(f'{MODEL}/mlp_upgraded_wrapper.pkl', 'rb') as f: mlp_up = pickle.load(f)

P_xgb_test = xgb_up.predict_proba(X_test_v2)
P_mlp_test = mlp_up.predict_proba(X_test_v2_sc)

P_xgb_val = xgb_up.predict_proba(X_val_v2)
P_mlp_val = mlp_up.predict_proba(X_val_v2_sc)

print("="*60)
print("1. PROBABILITY FUSION (Upgraded XGBoost + Modern MLP)")
print("="*60)
for w in [0.3, 0.4, 0.5, 0.6, 0.7]:
    p_f = w * P_xgb_test + (1 - w) * P_mlp_test
    pred = np.argmax(p_f, axis=1)
    acc = accuracy_score(y_test, pred) * 100
    mf1 = f1_score(y_test, pred, average='macro') * 100
    rec = recall_score(y_test, pred, average=None) * 100
    prec = precision_score(y_test, pred, average=None) * 100
    cm = confusion_matrix(y_test, pred)
    print(f"Weight {w:.1f} XGB + {1-w:.1f} MLP:")
    print(f"  Accuracy: {acc:.3f}% ({np.sum(pred == y_test)} / 30,000 correct)")
    print(f"  Macro F1: {mf1:.3f}%")
    print(f"  High Recall: {rec[2]:.2f}% | High Prec: {prec[2]:.2f}% | High as Low: {cm[2, 0]}")

print("\n"+"="*60)
print("2. STACKING META-LEARNER (Trained on 75,000 Validation Probas)")
print("="*60)
for C in [1.0, 10.0, 50.0, 100.0, 500.0]:
    lr = LogisticRegression(C=C, max_iter=2000, random_state=42)
    lr.fit(np.hstack([P_xgb_val, P_mlp_val]), y_val)
    pred_meta = lr.predict(np.hstack([P_xgb_test, P_mlp_test]))
    acc_m = accuracy_score(y_test, pred_meta) * 100
    mf1_m = f1_score(y_test, pred_meta, average='macro') * 100
    rec_m = recall_score(y_test, pred_meta, average=None) * 100
    cm_m = confusion_matrix(y_test, pred_meta)
    print(f"Stacking LR Meta (C={C:>5.1f}):")
    print(f"  Accuracy: {acc_m:.3f}% ({np.sum(pred_meta == y_test)} / 30,000 correct)")
    print(f"  Macro F1: {mf1_m:.3f}%")
    print(f"  High Recall: {rec_m[2]:.2f}% | High as Low: {cm_m[2, 0]}")

print("\n"+"="*60)
print("3. SOFT DYNAMIC CONFIDENCE GATING")
print("="*60)
# When XGB is very confident (> theta), use XGB; otherwise fuse with MLP
for theta in [0.85, 0.90, 0.95]:
    xgb_max = np.max(P_xgb_test, axis=1)
    gated_p = np.where(xgb_max[:, None] >= theta, P_xgb_test, 0.4 * P_xgb_test + 0.6 * P_mlp_test)
    pred_g = np.argmax(gated_p, axis=1)
    acc_g = accuracy_score(y_test, pred_g) * 100
    mf1_g = f1_score(y_test, pred_g, average='macro') * 100
    cm_g = confusion_matrix(y_test, pred_g)
    print(f"Gating (theta={theta:.2f}):")
    print(f"  Accuracy: {acc_g:.3f}% | Macro F1: {mf1_g:.3f}% | High as Low: {cm_g[2,0]}")

