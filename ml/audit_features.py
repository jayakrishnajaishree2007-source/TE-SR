import pandas as pd
import numpy as np

train = pd.read_csv("ml/data/peak_stress_train_350000.csv")
vanet = pd.read_csv("ml/data/vanet_mapped_to_network_20_features.csv")

FEATS = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

print("=== CANONICAL TRAINING DATA (peak_stress_train_350000) MEANS PER CLASS ===")
train_means = train.groupby('congestion_level')[FEATS].mean()
print(train_means.T.round(2))

print("\n=== VANET MAPPED DATA MEANS PER CLASS ===")
# Normalize label case
vanet['congestion_level_norm'] = vanet['congestion_level'].str.capitalize()
vanet_means = vanet.groupby('congestion_level_norm')[FEATS].mean()
print(vanet_means.T.round(2))

