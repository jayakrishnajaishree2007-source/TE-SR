import sys
import json
import urllib.request
import urllib.error

BASE_URL = "http://localhost:8000"

def test_health():
    print("[*] Testing GET /health ...")
    url = f"{BASE_URL}/health"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req) as resp:
            if resp.status != 200:
                print(f"[FAIL] /health returned HTTP status {resp.status}")
                return False
            data = json.loads(resp.read().decode())
            print(f"[PASS] /health response: {json.dumps(data, indent=2)}")
            if data.get("status") != "ok" or not data.get("model_loaded"):
                print("[FAIL] /health payload invalid!")
                return False
            return True
    except Exception as e:
        print(f"[FAIL] /health error: {e}")
        return False

def test_model_info():
    print("\n[*] Testing GET /model/info ...")
    url = f"{BASE_URL}/model/info"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req) as resp:
            if resp.status != 200:
                print(f"[FAIL] /model/info returned HTTP status {resp.status}")
                return False
            data = json.loads(resp.read().decode())
            print(f"[PASS] /model/info response: {json.dumps(data, indent=2)}")
            if data.get("features") != 20 or data.get("inference") != "REAL XGBOOST INFERENCE":
                print("[FAIL] /model/info payload invalid!")
                return False
            return True
    except Exception as e:
        print(f"[FAIL] /model/info error: {e}")
        return False

def test_prediction():
    print("\n[*] Testing POST /predict ...")
    url = f"{BASE_URL}/predict"
    payload = {
        "traffic_demand_mbps": 850,
        "throughput_mbps": 820,
        "bandwidth_mbps": 1000,
        "link_utilization_pct": 85,
        "packet_rate_pps": 50000,
        "active_flow_count": 80,
        "flow_duration_sec": 120,
        "average_packet_size_bytes": 1200,
        "latency_ms": 25,
        "rtt_ms": 30,
        "jitter_ms": 4,
        "packet_loss_pct": 0.8,
        "tx_errors": 0,
        "rx_errors": 0,
        "dropped_packets": 20,
        "queue_length_packets": 300,
        "queue_size_bytes": 360000,
        "queue_utilization_pct": 70,
        "queue_delay_ms": 8,
        "traffic_growth_rate_pct": 12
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
                print(f"[FAIL] /predict returned HTTP status {resp.status}")
                return False
            res = json.loads(resp.read().decode())
            print(f"[PASS] /predict response: {json.dumps(res, indent=2)}")
            
            prediction = res.get("prediction")
            probabilities = res.get("probabilities", {})
            
            if prediction not in ["LOW", "MEDIUM", "HIGH"]:
                print(f"[FAIL] Invalid prediction class: {prediction}")
                return False
                
            for k in ["LOW", "MEDIUM", "HIGH"]:
                if k not in probabilities:
                    print(f"[FAIL] Missing probability key: {k}")
                    return False
                    
            print(f"[SUCCESS] Prediction verified: {prediction} with probabilities {probabilities}")
            return True
    except Exception as e:
        print(f"[FAIL] /predict error: {e}")
        return False

def main():
    print("==================================================")
    print("   XGBoost Predictive Backend Test Suite")
    print("==================================================")
    
    h_ok = test_health()
    i_ok = test_model_info()
    p_ok = test_prediction()
    
    if h_ok and i_ok and p_ok:
        print("\n[ALL PASSED] All backend prediction checks completed successfully.")
        sys.exit(0)
    else:
        print("\n[FAILED] One or more backend tests failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()
