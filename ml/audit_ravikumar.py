import pandas as pd

df = pd.read_csv("/home/jayakrishna/sr-project/ml/data/ravikumar_network_20_features.csv")
print("Total rows:", len(df))
print("\nClass counts:")
print(df["congestion_level"].value_counts())

cols = ["link_utilization_pct", "latency_ms", "packet_loss_pct", "queue_utilization_pct", "dropped_packets"]
print("\nPer-class means:")
print(df.groupby("congestion_level")[cols].mean().round(2))

