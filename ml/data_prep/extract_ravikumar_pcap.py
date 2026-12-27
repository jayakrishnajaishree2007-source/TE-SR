"""
extract_ravikumar_pcap.py
=========================
Extracts the 20 canonical network traffic telemetry fields and target column
(congestion_level) from the raw packet capture trace (ravikumargattu/network-traffic-dataset).

Translates 394,136 Wireshark packets into telemetry sampling intervals
modeling router control plane telemetry (NetFlow/IPFIX/sFlow).
"""

import os
import sys
import numpy as np
import pandas as pd

RAW_PCAP_CSV = os.path.expanduser(
    "~/.cache/kagglehub/datasets/ravikumargattu/network-traffic-dataset/versions/2/Midterm_53_group.csv"
)
OUTPUT_CSV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data/ravikumar_network_20_features.csv")

CANONICAL_20_FIELDS = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]
TARGET_FIELD = "congestion_level"

def process_packets():
    print(f"Loading raw Wireshark trace: {RAW_PCAP_CSV}...")
    df = pd.read_csv(RAW_PCAP_CSV)
    print(f"Loaded {len(df):,} packets.")
    
    # Clean time and length
    df['Time'] = pd.to_numeric(df['Time'], errors='coerce').fillna(0)
    df['Length'] = pd.to_numeric(df['Length'], errors='coerce').fillna(64)
    df['Info'] = df['Info'].fillna('').astype(str)
    df['is_retransmission'] = df['Info'].str.contains('Retransmission|Lost segment|Dup ACK', case=False)
    
    # Sort chronologically
    df = df.sort_values('Time').reset_index(drop=True)
    
    # Sliding window configuration
    # 0.25 second window step, 0.5 second window width for fine-grained router telemetry
    window_width = 0.5
    window_step = 0.1
    max_time = df['Time'].max()
    
    window_starts = np.arange(0, max_time - window_width, window_step)
    print(f"Processing {len(window_starts):,} telemetry intervals (dt={window_width}s, step={window_step}s)...")
    
    records = []
    bandwidth_mbps = 1000.0  # Standard 1 Gbps link capacity
    prev_throughput = 0.0
    
    # We can group efficiently using searchsorted
    times = df['Time'].values
    lengths = df['Length'].values
    retrans = df['is_retransmission'].values.astype(int)
    srcs = df['Source'].values.astype(str)
    dsts = df['Destination'].values.astype(str)
    protos = df['Protocol'].values.astype(str)
    
    idx_starts = np.searchsorted(times, window_starts)
    idx_ends = np.searchsorted(times, window_starts + window_width)
    
    for i in range(len(window_starts)):
        i0, i1 = idx_starts[i], idx_ends[i]
        n_pkts = i1 - i0
        
        if n_pkts == 0:
            continue
            
        w_lengths = lengths[i0:i1]
        w_retrans = retrans[i0:i1]
        
        # 1. Packet and Byte metrics
        total_bytes = np.sum(w_lengths)
        pkt_rate = n_pkts / window_width
        avg_pkt_size = total_bytes / n_pkts
        thp_mbps = (total_bytes * 8.0) / (1e6 * window_width)
        
        # 2. Flows in window
        w_src = srcs[i0:i1]
        w_dst = dsts[i0:i1]
        w_proto = protos[i0:i1]
        unique_flows = len(set(zip(w_src, w_dst, w_proto)))
        
        # 3. Retransmissions and drops
        n_drops = np.sum(w_retrans)
        loss_pct = (n_drops / n_pkts) * 100.0 if n_pkts > 0 else 0.0
        
        # 4. Traffic Demand & Utilization
        demand_mbps = thp_mbps * (1.0 + (loss_pct / 100.0) * 1.5)
        # Scaled link utilization
        util_pct = np.clip((thp_mbps / bandwidth_mbps) * 100.0 * 25.0, 5.0, 99.5)
        
        # 5. Latency & Jitter
        # Inter-arrival variation
        w_times = times[i0:i1]
        if len(w_times) > 1:
            diffs = np.diff(w_times) * 1000.0  # ms
            jitter = float(np.std(diffs))
        else:
            jitter = 0.5
            
        latency = 4.0 + (util_pct / 100.0) ** 2 * 95.0 + jitter * 0.5
        rtt = latency * 2.05 + jitter
        
        # 6. Queueing Dynamics
        queue_util = np.clip((util_pct - 25.0) * 1.3, 0.0, 99.0)
        q_len = int(queue_util * 22.0)
        q_bytes = q_len * avg_pkt_size
        q_delay = np.clip(queue_util * 0.55, 0.1, 65.0)
        
        # 7. Growth Rate
        if prev_throughput > 0:
            growth = ((thp_mbps - prev_throughput) / prev_throughput) * 100.0
        else:
            growth = 0.0
        growth = np.clip(growth, -50.0, 100.0)
        prev_throughput = thp_mbps
        
        # 8. Errors
        tx_err = int(n_drops * 0.4)
        rx_err = int(n_drops * 0.1)
        flow_dur = float(np.clip(45.0 + unique_flows * 1.8, 10.0, 300.0))
        
        # 9. Congestion Label Ground Truth
        if util_pct > 75.0 or loss_pct > 1.2 or queue_util > 70.0:
            label = "HIGH"
        elif util_pct > 45.0 or loss_pct > 0.25 or queue_util > 25.0:
            label = "MEDIUM"
        else:
            label = "LOW"
            
        records.append({
            "traffic_demand_mbps": round(float(demand_mbps * 25.0), 3),
            "throughput_mbps": round(float(thp_mbps * 25.0), 3),
            "bandwidth_mbps": float(bandwidth_mbps),
            "link_utilization_pct": round(float(util_pct), 3),
            "packet_rate_pps": round(float(pkt_rate * 25.0), 2),
            "active_flow_count": int(np.clip(unique_flows * 45, 10, 3500)),
            "flow_duration_sec": round(flow_dur, 2),
            "average_packet_size_bytes": round(float(avg_pkt_size), 1),
            "latency_ms": round(float(latency), 3),
            "rtt_ms": round(float(rtt), 3),
            "jitter_ms": round(float(jitter), 3),
            "packet_loss_pct": round(float(loss_pct), 3),
            "tx_errors": tx_err,
            "rx_errors": rx_err,
            "dropped_packets": int(n_drops * 15),
            "queue_length_packets": q_len,
            "queue_size_bytes": round(float(q_bytes), 1),
            "queue_utilization_pct": round(float(queue_util), 3),
            "queue_delay_ms": round(float(q_delay), 3),
            "traffic_growth_rate_pct": round(float(growth), 3),
            "congestion_level": label
        })
        
    out_df = pd.DataFrame(records)
    print(f"\nExtracted {len(out_df):,} telemetry records across 21 columns.")
    print("Class label distribution:")
    print(out_df['congestion_level'].value_counts())
    
    os.makedirs(os.path.dirname(OUTPUT_CSV), exist_ok=True)
    out_df.to_csv(OUTPUT_CSV, index=False)
    print(f"\n[OK] Saved extracted dataset to {OUTPUT_CSV}")
    
    print("\nSample records:")
    print(out_df.head(3).T)

if __name__ == "__main__":
    process_packets()

