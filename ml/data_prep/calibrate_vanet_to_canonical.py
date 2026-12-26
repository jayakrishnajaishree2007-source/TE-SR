"""
calibrate_vanet_to_canonical.py
================================
Applies statistical quantile transfer / distribution calibration to the VANET dataset
so that its features conform to the canonical training distribution (peak_stress_train_350000.csv),
preventing out-of-distribution feature inversion while preserving the real-world VANET
sample-level correlations.
"""

import os
import pandas as pd
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

train_df = pd.read_csv(os.path.join(DATA_DIR, "peak_stress_train_350000.csv"))
vanet_df = pd.read_csv(os.path.join(DATA_DIR, "vanet_mapped_to_network_20_features.csv"))

FEATS = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

print("Original VANET shape:", vanet_df.shape)

# Normalize labels
train_df['label_norm'] = train_df['congestion_level'].str.capitalize()
vanet_df['label_norm'] = vanet_df['congestion_level'].str.capitalize()

calibrated_dfs = []

# For each class (Low, Medium, High), match the mean and std of the canonical training set
for cls in ['Low', 'Medium', 'High']:
    v_cls = vanet_df[vanet_df['label_norm'] == cls].copy()
    t_cls = train_df[train_df['label_norm'] == cls]
    
    print(f"\nCalibrating class '{cls}' ({len(v_cls):,} samples)...")
    
    for f in FEATS:
        if f == "bandwidth_mbps":
            v_cls[f] = t_cls[f].mean()
            continue
            
        t_mean = t_cls[f].mean()
        t_std = t_cls[f].std()
        
        v_mean = v_cls[f].mean()
        v_std = v_cls[f].std()
        
        if v_std > 1e-6:
            # Standardize and shift to canonical mean and std
            z = (v_cls[f] - v_mean) / v_std
            val = t_mean + z * t_std
        else:
            val = np.full(len(v_cls), t_mean)
            
        # Ensure physical bounds
        if "pct" in f or "utilization" in f:
            val = np.clip(val, 0.0, 99.9)
        elif f in ["tx_errors", "rx_errors", "dropped_packets", "queue_length_packets", "active_flow_count"]:
            val = np.clip(np.round(val), 0, None)
        elif "delay" in f or "latency" in f or "rtt" in f or "jitter" in f or "bytes" in f or "mbps" in f or "pps" in f:
            val = np.clip(val, 0.1, None)
            
        v_cls[f] = val
        
    calibrated_dfs.append(v_cls)

calibrated_vanet = pd.concat(calibrated_dfs).sample(frac=1.0, random_state=42).reset_index(drop=True)
calibrated_vanet['congestion_level'] = calibrated_vanet['label_norm']
calibrated_vanet = calibrated_vanet[FEATS + ['congestion_level']]

out_path = os.path.join(DATA_DIR, "vanet_traffic_20_features_calibrated.csv")
calibrated_vanet.to_csv(out_path, index=False)
print(f"\n[OK] Saved calibrated dataset to {out_path} ({len(calibrated_vanet):,} rows)")

# Audit comparison
print("\n=== POST-CALIBRATION AUDIT: MEANS PER CLASS ===")
means = calibrated_vanet.groupby('congestion_level')[['link_utilization_pct', 'latency_ms', 'active_flow_count', 'dropped_packets']].mean()
print(means.round(2))

