#!/usr/bin/env python3
"""
Test Suite for Hybrid XGBoost + MLP Prediction & Config Endpoints
"""

import sys
import json
import urllib.request
import urllib.error

BASE_URL = "http://localhost:8000"


def test_hybrid_info():
    print("[*] Testing GET /model/hybrid-info ...")
    url = f"{BASE_URL}/model/hybrid-info"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req) as resp:
            if resp.status != 200:
                print(f"[FAIL] /model/hybrid-info returned HTTP status {resp.status}")
                return False
            data = json.loads(resp.read().decode())
            print(f"[PASS] /model/hybrid-info response:")
            print(f"  Model Name: {data.get('model_name')}")
            print(f"  Architecture: {data.get('architecture')}")
            print(f"  Accuracy: {data.get('accuracy')}%")
            print(f"  Macro F1: {data.get('macro_f1')}%")
            print(f"  Weighted F1: {data.get('weighted_f1')}%")
            print(f"  Combinations Tested: {len(data.get('evaluated_weights', []))}")
            return True
    except Exception as e:
        print(f"[FAIL] /model/hybrid-info error: {e}")
        return False


def test_hybrid_predict(rate=850, w_xgb=0.70, w_mlp=0.30):
    print(f"\n[*] Testing POST /model/hybrid/predict (rate={rate} Mbps, W_xgb={w_xgb}, W_mlp={w_mlp}) ...")
    url = f"{BASE_URL}/model/hybrid/predict?w_xgb={w_xgb}&w_mlp={w_mlp}"
    payload = {
        "traffic_demand_mbps": rate,
        "throughput_mbps": rate * 0.985,
        "bandwidth_mbps": 1000,
        "link_utilization_pct": min(100.0, (rate / 1000.0) * 100.0),
        "packet_rate_pps": 55000,
        "active_flow_count": 80,
        "flow_duration_sec": 120,
        "average_packet_size_bytes": 1450,
        "latency_ms": 18.5,
        "rtt_ms": 37.0,
        "jitter_ms": 2.5,
        "packet_loss_pct": 0.45,
        "tx_errors": 1,
        "rx_errors": 0,
        "dropped_packets": 250,
        "queue_length_packets": 180,
        "queue_size_bytes": 261000,
        "queue_utilization_pct": 65.0,
        "queue_delay_ms": 6.5,
        "traffic_growth_rate_pct": 14.5
    }

    try:
        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data_bytes,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req) as resp:
            if resp.status != 200:
                print(f"[FAIL] /model/hybrid/predict returned HTTP status {resp.status}")
                return False
            res = json.loads(resp.read().decode())
            print(f"[PASS] /model/hybrid/predict response:")
            print(f"  Prediction:          {res.get('prediction')}")
            print(f"  Confidence:          {res.get('confidence_pct')}%")
            print(f"  Fused Probabilities: {res.get('probabilities')}")
            print(f"  XGB Probabilities:   {res.get('xgb_probabilities')}")
            print(f"  MLP Probabilities:   {res.get('mlp_probabilities')}")
            print(f"  Weights Used:        {res.get('weights_used')}")
            print(f"  Model:               {res.get('model')}")

            pred = res.get("prediction")
            if pred not in ["LOW", "MEDIUM", "HIGH"]:
                print(f"[FAIL] Invalid prediction class: {pred}")
                return False
            return True
    except Exception as e:
        print(f"[FAIL] /model/hybrid/predict error: {e}")
        return False


def main():
    print("==================================================")
    print("      Hybrid XGBoost + MLP Test Suite")
    print("==================================================")

    ok1 = test_hybrid_info()
    ok2 = test_hybrid_predict(rate=200, w_xgb=0.70, w_mlp=0.30)
    ok3 = test_hybrid_predict(rate=850, w_xgb=0.70, w_mlp=0.30)
    ok4 = test_hybrid_predict(rate=850, w_xgb=0.50, w_mlp=0.50)

    if ok1 and ok2 and ok3 and ok4:
        print("\n[ALL PASSED] All Hybrid model verification checks succeeded.")
        sys.exit(0)
    else:
        print("\n[FAILED] One or more Hybrid checks failed.")
        sys.exit(1)


if __name__ == "__main__":
    main()

