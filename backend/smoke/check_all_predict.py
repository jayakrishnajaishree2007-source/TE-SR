import urllib.request, json
req = urllib.request.Request(
    'http://localhost:8000/model/all/predict',
    data=json.dumps({'traffic_demand_mbps': 1450.0, 'link_utilization_pct': 72.5, 'packet_loss_pct': 0.5}).encode(),
    headers={'Content-Type': 'application/json'}
)
with urllib.request.urlopen(req) as r:
    data = json.loads(r.read())
    print('STATUS:', data.get('status'))
    print('CHAMPION:', data.get('champion_model'))
    print('PREDICTION:', data.get('final_prediction'), data.get('final_confidence'))
    for k, v in data.get('models', {}).items():
        print(f"  {k}: {v.get('prediction')} ({v.get('confidence')}%)")

