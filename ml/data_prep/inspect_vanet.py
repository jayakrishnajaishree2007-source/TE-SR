"""
inspect_vanet.py
Inspect the downloaded Kaggle VANET Traffic Congestion dataset
"""
import os
import pandas as pd
import numpy as np

VANET_PATH = os.path.expanduser("~/.cache/kagglehub/datasets/ucimachinelearning/vanet-traffic-congestion-dataset/versions/2/vanet_traffic_data.csv")

def inspect():
    print(f"Loading {VANET_PATH}...")
    df = pd.read_csv(VANET_PATH)
    print(f"\nShape: {df.shape[0]:,} rows x {df.shape[1]} columns")
    print("\n--- Columns in Kaggle VANET Dataset ---")
    for i, col in enumerate(df.columns, 1):
        print(f"{i:2d}. {col} (dtype: {df[col].dtype})")
    
    print("\n--- Label Distribution ---")
    print(df['label'].value_counts())
    
    print("\n--- Sample Summary Stats ---")
    num_cols = ['avg_speed_kmph', 'density_veh_per_km', 'channel_busy_ratio_pct', 
                'msg_rate_hz', 'avg_comm_delay_ms', 'packet_loss_pct', 'congestion_pressure']
    print(df[num_cols].describe().round(2))

if __name__ == "__main__":
    inspect()
