import urllib.request, json

base = 'http://localhost:8000'
payload = json.dumps({'traffic_demand_mbps': 750}).encode('utf-8')
headers = {'Content-Type': 'application/json'}

req = urllib.request.Request(f'{base}/model/all/predict', data=payload, headers=headers)
with urllib.request.urlopen(req) as r:
    data = json.loads(r.read().decode())
    print('Champion Model:', data.get('champion_model'))
    print('Final Prediction:', data.get('final_prediction'), data.get('final_confidence'))
    for k, v in data.get('models', {}).items():
        print(f"  - {k}: {v.get('name')} -> {v.get('prediction')} ({v.get('confidence')}%) [{v.get('latency_ms')} ms]")

req2 = urllib.request.Request(f'{base}/model/hybrid/predict?mode=gated', data=payload, headers=headers)
with urllib.request.urlopen(req2) as r:
    d2 = json.loads(r.read().decode())
    print(f"\nHybrid Gated Endpoint: {d2.get('model')} ({d2.get('accuracy')}) -> {d2.get('prediction')} ({d2.get('confidence_pct')}%)")

req3 = urllib.request.Request(f'{base}/model/hybrid/predict?mode=stacking', data=payload, headers=headers)
with urllib.request.urlopen(req3) as r:
    d3 = json.loads(r.read().decode())
    print(f"Hybrid Stacking Endpoint: {d3.get('model')} ({d3.get('accuracy')}) -> {d3.get('prediction')} ({d3.get('confidence_pct')}%)")

