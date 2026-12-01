import pickle, json, pandas as pd, numpy as np

with open("ml/model/random_forest_model.pkl", "rb") as f:
    rf = pickle.load(f)
with open("ml/model/xgboost_model.pkl", "rb") as f:
    xgb = pickle.load(f)
with open("ml/model/mlp_model.pkl", "rb") as f:
    mlp = pickle.load(f)

print("RF classes_:", getattr(rf, "classes_", None))
print("XGB classes_:", getattr(xgb, "classes_", None))
print("MLP classes_:", getattr(mlp, "classes_", None))

df = pd.read_csv("ml/data/vanet_mapped_to_network_20_features.csv").head(10)
FEATS = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]
X = df[FEATS].values
print("\nTrue labels:", df["congestion_level"].tolist())
print("RF pred:", rf.predict(X))
print("XGB pred:", xgb.predict(X))
print("MLP pred:", mlp.predict(X))

