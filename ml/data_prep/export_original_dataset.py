"""Extract clean 900-sample original dataset (20 features + target)."""
import os
import pandas as pd

df = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "model/prediction_output_stratified.csv"))
print(f"Total rows: {len(df)}")
print(f"congestion_level distribution:\n{df['congestion_level'].value_counts()}")

features = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

df_clean = df[features + ["congestion_level"]]
df_clean.to_csv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "model/original_training_dataset_900.csv"), index=False)
df_clean.to_excel(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "model/original_training_dataset_900.xlsx"), index=False)

print(f"\nClean dataset shape: {df_clean.shape}")
print("Saved: original_training_dataset_900.csv")
print("Saved: original_training_dataset_900.xlsx")

