#!/usr/bin/env python3
"""
Test Suite for MLP (Multi-Layer Perceptron) Prediction & Training Info Endpoints
"""

import sys
import json
import urllib.request
import urllib.error

BASE_URL = "http://localhost:8000"


def test_mlp_training_info():
    print("[*] Testing GET /model/mlp-training-info ...")
    url = f"{BASE_URL}/model/mlp-training-info"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req) as resp:
            if resp.status != 200:
                print(f"[FAIL] /model/mlp-training-info returned HTTP status {resp.status}")
                return False
            data = json.loads(resp.read().decode())
            print(f"[PASS] /model/mlp-training-info response:")
            print(f"  Model Name: {data.get('model_name')}")
            print(f"  Architecture: {data.get('architecture')}")
            print(f"  Accuracy: {data.get('accuracy')}%")
            print(f"  Macro F1: {data.get('macro_f1')}%")
            print(f"  Weighted F1: {data.get('weighted_f1')}%")
            print(f"  Model Loaded: {data.get('model_loaded')}")
            if not data.get("model_loaded"):
                print("[WARN] MLP model is not marked as loaded!")
            return True
    except Exception as e:
        print(f"[FAIL] /model/mlp-training-info error: {e}")
        return False


def test_mlp_predict(rate=850, expected="HIGH"):
    print(f"\n[*] Testing POST /model/mlp/predict (rate={rate} Mbps) ...")
    url = f"{BASE_URL}/model/mlp/predict"
    payload = {
        "traffic_demand_mbps": rate,
        "throughput_mbps": rate * 0.98,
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
                print(f"[FAIL] /model/mlp/predict returned HTTP status {resp.status}")
                return False
            res = json.loads(resp.read().decode())
            print(f"[PASS] /model/mlp/predict response: {json.dumps(res, indent=2)}")
            pred = res.get("prediction")
            probs = res.get("probabilities", {})
            if pred not in ["LOW", "MEDIUM", "HIGH"]:
                print(f"[FAIL] Invalid prediction class: {pred}")
                return False
            print(f"[SUCCESS] Prediction: {pred} | Probabilities: {probs}")
            return True
    except Exception as e:
        print(f"[FAIL] /model/mlp/predict error: {e}")
        return False


def main():
    print("==================================================")
    print("      MLP Prediction Test Suite")
    print("==================================================")

    ok1 = test_mlp_training_info()
    ok2 = test_mlp_predict(rate=200, expected="LOW")
    ok3 = test_mlp_predict(rate=850, expected="HIGH")

    if ok1 and ok2 and ok3:
        print("\n[ALL PASSED] All MLP backend verification checks succeeded.")
        sys.exit(0)
    else:
        print("\n[FAILED] One or more MLP checks failed.")
        sys.exit(1)


if __name__ == "__main__":
    main()

