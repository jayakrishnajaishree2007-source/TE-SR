"""
extract_20_fields.py
====================
Extracts and validates the 20 canonical network traffic telemetry fields
and target column (congestion_level) for Segment Routing AI prediction.

Canonical 20 Fields:
 1. traffic_demand_mbps
 2. throughput_mbps
 3. bandwidth_mbps
 4. link_utilization_pct
 5. packet_rate_pps
 6. active_flow_count
 7. flow_duration_sec
 8. average_packet_size_bytes
 9. latency_ms
10. rtt_ms
11. jitter_ms
12. packet_loss_pct
13. tx_errors
14. rx_errors
15. dropped_packets
16. queue_length_packets
17. queue_size_bytes
18. queue_utilization_pct
19. queue_delay_ms
20. traffic_growth_rate_pct

Target Column:
21. congestion_level (LOW, MEDIUM, HIGH)
"""

import os
import sys
import numpy as np
import pandas as pd

# 20 Canonical Feature Columns
CANONICAL_20_FIELDS = [
    "traffic_demand_mbps",
    "throughput_mbps",
    "bandwidth_mbps",
    "link_utilization_pct",
    "packet_rate_pps",
    "active_flow_count",
    "flow_duration_sec",
    "average_packet_size_bytes",
    "latency_ms",
    "rtt_ms",
    "jitter_ms",
    "packet_loss_pct",
    "tx_errors",
    "rx_errors",
    "dropped_packets",
    "queue_length_packets",
    "queue_size_bytes",
    "queue_utilization_pct",
    "queue_delay_ms",
    "traffic_growth_rate_pct"
]

TARGET_FIELD = "congestion_level"
ALL_21_COLUMNS = CANONICAL_20_FIELDS + [TARGET_FIELD]

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(PROJECT_ROOT, "ml", "data")
VANET_KAGGLE_PATH = os.path.expanduser(
    "~/.cache/kagglehub/datasets/ucimachinelearning/vanet-traffic-congestion-dataset/versions/2/vanet_traffic_data.csv"
)

def extract_from_existing_network_dataset(input_csv_path, output_csv_path=None):
    """
    Extracts the 20 fields and target column from an existing project dataset.
    """
    print(f"\n[1] Loading existing network telemetry dataset from: {input_csv_path}")
    df = pd.read_csv(input_csv_path)
    
    # Check for presence of canonical columns
    missing = [c for c in ALL_21_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset missing required canonical columns: {missing}")
    
    extracted_df = df[ALL_21_COLUMNS].copy()
    print(f"Extracted shape: {extracted_df.shape[0]:,} rows x {extracted_df.shape[1]} columns")
    print(f"Target distribution:\n{extracted_df[TARGET_FIELD].value_counts()}")
    
    if output_csv_path:
        os.makedirs(os.path.dirname(os.path.abspath(output_csv_path)), exist_ok=True)
        extracted_df.to_csv(output_csv_path, index=False)
        print(f"Saved extracted 20 fields to: {output_csv_path}")
        
    return extracted_df

def map_vanet_to_20_network_fields(vanet_csv_path, output_csv_path=None):
    """
    Mathematically maps and transforms Kaggle VANET vehicular & wireless communication
    records into the 20 canonical network telemetry fields, calibrated to the project's
    operational distributions (Low / Medium / High congestion).
    """
    print(f"\n[2] Transforming Kaggle VANET dataset from: {vanet_csv_path}")
    if not os.path.exists(vanet_csv_path):
        raise FileNotFoundError(f"VANET dataset not found at {vanet_csv_path}")
        
    vdf = pd.read_csv(vanet_csv_path)
    n = len(vdf)
    print(f"Loaded {n:,} VANET raw records across {vdf.shape[1]} columns.")
    
    # Map Target Label
    # Free-flow -> LOW, Moderate -> MEDIUM, Heavy & Gridlock -> HIGH
    label_map = {
        'Free-flow': 'LOW',
        'Moderate': 'MEDIUM',
        'Heavy': 'HIGH',
        'Gridlock': 'HIGH'
    }
    target = vdf['label'].map(label_map).fillna('MEDIUM')
    
    # Base network bandwidth (standard backbone core link: 1000 Mbps)
    bandwidth_mbps = np.full(n, 1000.0)
    
    # Link Utilization (%): Normalized from channel busy ratio and vehicular occupancy
    # Calibrated to network ranges: LOW ~ 10-45%, MEDIUM ~ 45-75%, HIGH ~ 75-99%
    util_raw = 0.6 * vdf['channel_busy_ratio_pct'] + 0.4 * vdf['occupancy_pct']
    link_utilization_pct = np.clip(util_raw, 5.0, 99.5)
    
    # Traffic demand and throughput
    traffic_demand_mbps = link_utilization_pct * (bandwidth_mbps / 100.0)
    # Under high congestion, throughput saturates below demand
    loss_factor = np.clip(vdf['packet_loss_pct'] / 100.0, 0.0, 0.5)
    throughput_mbps = traffic_demand_mbps * (1.0 - loss_factor)
    
    # Packet Loss (%)
    packet_loss_pct = np.clip(vdf['packet_loss_pct'], 0.0, 35.0)
    
    # Latency (ms): mapped from communication delay (avg_comm_delay_ms)
    # Typical core IP latency: LOW: 2-15ms, MEDIUM: 15-45ms, HIGH: 45-180ms
    latency_ms = np.clip(vdf['avg_comm_delay_ms'] * 0.75, 1.5, 200.0)
    
    # Jitter (ms) and RTT (ms)
    jitter_ms = np.clip(latency_ms * 0.15 + np.abs(vdf['avg_accel_ms2']) * 0.8, 0.2, 35.0)
    rtt_ms = latency_ms * 2.05 + jitter_ms
    
    # Packet Rate (pps): standard IP MTU packet rates
    avg_pkt_size = np.clip(1460 - vdf['density_veh_per_km'] * 2.5, 512, 1500)
    packet_rate_pps = np.clip((throughput_mbps * 1e6) / (avg_pkt_size * 8.0), 1000.0, 150000.0)
    
    # Active Flow Count
    active_flow_count = np.clip((vdf['flow_veh_per_hr'] * 1.5).astype(int), 5, 3500)
    flow_duration_sec = np.clip(vdf['avg_wait_time_s'] * 1.2 + 25.0, 10.0, 300.0)
    
    # Queue Dynamics
    queue_utilization_pct = np.clip(vdf['queue_length_veh'] * 1.5 + (link_utilization_pct - 50).clip(lower=0) * 1.2, 0.0, 99.9)
    queue_length_packets = (queue_utilization_pct * 25.0).astype(int)
    queue_size_bytes = queue_length_packets * avg_pkt_size
    queue_delay_ms = np.clip(queue_utilization_pct * 0.65, 0.1, 75.0)
    
    # Dropped Packets and Errors
    dropped_packets = np.where(packet_loss_pct > 0.5, (packet_rate_pps * (packet_loss_pct / 100.0) * 0.1).astype(int), 0)
    tx_errors = np.where(packet_loss_pct > 2.0, np.clip((vdf['wireless_congestion_intensity'] * 0.5).astype(int), 0, 20), 0)
    rx_errors = np.where(packet_loss_pct > 5.0, np.clip((vdf['wireless_congestion_intensity'] * 0.2).astype(int), 0, 10), 0)
    
    # Traffic Growth Rate (%)
    traffic_growth_rate_pct = np.clip(vdf['avg_accel_ms2'] * 12.0 + (link_utilization_pct - 50.0) * 0.3, -30.0, 60.0)
    
    # Assemble the 20 canonical network fields
    mapped_df = pd.DataFrame({
        "traffic_demand_mbps": traffic_demand_mbps.round(3),
        "throughput_mbps": throughput_mbps.round(3),
        "bandwidth_mbps": bandwidth_mbps.round(1),
        "link_utilization_pct": link_utilization_pct.round(3),
        "packet_rate_pps": packet_rate_pps.round(2),
        "active_flow_count": active_flow_count,
        "flow_duration_sec": flow_duration_sec.round(2),
        "average_packet_size_bytes": avg_pkt_size.round(1),
        "latency_ms": latency_ms.round(3),
        "rtt_ms": rtt_ms.round(3),
        "jitter_ms": jitter_ms.round(3),
        "packet_loss_pct": packet_loss_pct.round(3),
        "tx_errors": tx_errors,
        "rx_errors": rx_errors,
        "dropped_packets": dropped_packets,
        "queue_length_packets": queue_length_packets,
        "queue_size_bytes": queue_size_bytes.round(1),
        "queue_utilization_pct": queue_utilization_pct.round(3),
        "queue_delay_ms": queue_delay_ms.round(3),
        "traffic_growth_rate_pct": traffic_growth_rate_pct.round(3),
        "congestion_level": target
    })
    
    print("\n--- Transformed 20 Network Fields Summary ---")
    print(f"Shape: {mapped_df.shape[0]:,} rows x {mapped_df.shape[1]} columns")
    print("\nTarget Label Distribution:")
    print(mapped_df['congestion_level'].value_counts())
    
    print("\nPer-Class Means of Core Telemetry Metrics:")
    metrics = ["link_utilization_pct", "latency_ms", "packet_loss_pct", "queue_utilization_pct", "dropped_packets"]
    print(mapped_df.groupby('congestion_level')[metrics].mean().round(2))
    
    if output_csv_path:
        os.makedirs(os.path.dirname(os.path.abspath(output_csv_path)), exist_ok=True)
        mapped_df.to_csv(output_csv_path, index=False)
        print(f"\n[OK] Saved transformed 20 network fields dataset to: {output_csv_path}")
        
    return mapped_df

if __name__ == "__main__":
    print("=" * 70)
    print("CANONICAL 20 NETWORK FIELDS EXTRACTION & MAPPING TOOL")
    print("=" * 70)
    
    # Step 1: Verify extraction on canonical project test set
    canon_test_path = os.path.join(DATA_DIR, "network_traffic_test_30000_balanced_calibrated.csv")
    if os.path.exists(canon_test_path):
        extract_from_existing_network_dataset(canon_test_path)
    
    # Step 2: Map Kaggle VANET dataset into the 20 network telemetry fields
    if os.path.exists(VANET_KAGGLE_PATH):
        out_mapped_path = os.path.join(DATA_DIR, "vanet_mapped_to_network_20_features.csv")
        map_vanet_to_20_network_fields(VANET_KAGGLE_PATH, out_mapped_path)
    else:
        print(f"[WARN] Kaggle VANET dataset not found at {VANET_KAGGLE_PATH}")
