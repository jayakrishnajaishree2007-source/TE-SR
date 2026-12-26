
import os
import xgboost as xgb, pandas as pd, numpy as np

model = xgb.XGBClassifier()
model.load_model(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "ml/model/xgboost_congestion_15min.json"))

feature_order = [
    'traffic_demand_mbps', 'throughput_mbps', 'bandwidth_mbps', 'link_utilization_pct',
    'packet_rate_pps', 'active_flow_count', 'flow_duration_sec', 'average_packet_size_bytes',
    'latency_ms', 'rtt_ms', 'jitter_ms', 'packet_loss_pct', 'tx_errors', 'rx_errors',
    'dropped_packets', 'queue_length_packets', 'queue_size_bytes', 'queue_utilization_pct',
    'queue_delay_ms', 'traffic_growth_rate_pct'
]

CLASS_NAMES = ['LOW', 'MEDIUM', 'HIGH']

def compute_telemetry_features(target_rate_mbps, measured_mbps, bandwidth_mbps=1000.0, prev_rate=None, duration_sec=60.0):
    tput = min(bandwidth_mbps, max(1.0, measured_mbps))
    util = min(100.0, (tput / bandwidth_mbps) * 100.0)
    u_norm = util / 100.0
    
    avg_pkt_size = 1450.0
    pps = (tput * 1e6) / (8.0 * avg_pkt_size)
    active_flows = int(20 + u_norm * 85)
    
    lat_ms = 4.5 + (u_norm ** 1.8) * 18.0
    rtt_ms = lat_ms * 2.0
    jitter_ms = 0.5 + u_norm * 1.8
    
    q_len = max(5.0, (u_norm ** 2.2) * 550.0)
    q_bytes = q_len * avg_pkt_size
    q_util = min(100.0, (q_len / 800.0) * 100.0)
    q_delay = (q_bytes * 8.0) / (bandwidth_mbps * 1e6) * 1000.0
    
    if util < 75.0:
        loss_pct = max(0.01, u_norm * 0.04)
        dropped_pkts = float(int(500 + u_norm * 300))
    else:
        loss_excess = (util - 75.0) / 25.0
        loss_pct = 0.04 + (loss_excess ** 1.5) * 1.2
        dropped_pkts = float(int(800 + (loss_excess ** 2) * 45000))
        
    if prev_rate and prev_rate > 0:
        growth = ((target_rate_mbps - prev_rate) / prev_rate) * 100.0
    else:
        growth = 0.5
    growth = float(max(-30.0, min(100.0, growth)))
    
    return {
        'traffic_demand_mbps': float(round(target_rate_mbps, 2)),
        'throughput_mbps': float(round(tput, 2)),
        'bandwidth_mbps': float(bandwidth_mbps),
        'link_utilization_pct': float(round(util, 2)),
        'packet_rate_pps': float(round(pps, 1)),
        'active_flow_count': float(active_flows),
        'flow_duration_sec': float(round(duration_sec, 1)),
        'average_packet_size_bytes': float(avg_pkt_size),
        'latency_ms': float(round(lat_ms, 2)),
        'rtt_ms': float(round(rtt_ms, 2)),
        'jitter_ms': float(round(jitter_ms, 2)),
        'packet_loss_pct': float(round(loss_pct, 4)),
        'tx_errors': 1.0,
        'rx_errors': 1.0,
        'dropped_packets': float(dropped_pkts),
        'queue_length_packets': float(round(q_len, 1)),
        'queue_size_bytes': float(round(q_bytes, 1)),
        'queue_utilization_pct': float(round(q_util, 2)),
        'queue_delay_ms': float(round(q_delay, 2)),
        'traffic_growth_rate_pct': float(round(growth, 2))
    }

rates = [100, 200, 300, 400, 500, 550, 600, 650, 700, 750, 800, 850, 900, 950, 1000]
prev = None
for r in rates:
    f = compute_telemetry_features(r, r * 0.985, prev_rate=prev)
    prev = r
    df = pd.DataFrame([f])[feature_order]
    pred_idx = int(model.predict(df)[0])
    probs = model.predict_proba(df)[0]
    u = f['link_utilization_pct']
    print(f'Rate {r:4d} Mbps (Util: {u:5.1f}%) -> Pred: {CLASS_NAMES[pred_idx]:6s} | P(LOW)={probs[0]:.3f}, P(MED)={probs[1]:.3f}, P(HIGH)={probs[2]:.3f}')
