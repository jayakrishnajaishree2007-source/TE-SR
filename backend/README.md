# Real XGBoost Inference Backend

FastAPI backend service for real-time XGBoost 15-minute link congestion prediction in Segment Routing traffic engineering.

## Setup & Activation

1. **Activate Virtual Environment**:
   ```bash
   cd ~/sr-project
   source .venv/bin/activate
   ```

2. **Start FastAPI Backend**:
   ```bash
   uvicorn backend.main:app --host 0.0.0.0 --port 8000
   ```

3. **Check Endpoints**:
   - Health Check: `http://localhost:8000/health`
   - Model Metadata: `http://localhost:8000/model/info`
   - Real Inference API: `http://localhost:8000/predict` (POST)

4. **Run Test Suite**:
   ```bash
   python backend/test_prediction.py
   ```

## Model Location
- Model Artifact: `ml/model/xgboost_congestion_15min.json`
- Imputation Medians: `ml/model/training_medians.csv`

## Intent Translation Module

Natural-language intents are parsed, validated against `topology.clab.yml`, and turned into versioned
SR policies by `backend/intent_engine` (mounted under `/api/intents` and `/api/policies`). Intents and
policies are stored in SQLite at `backend/data/intents.db` (set `INTENT_DB_PATH` to change it). See
[`intent_engine/README.md`](intent_engine/README.md) for the rules and endpoints.

Unit and API tests: `pip install -r backend/requirements-dev.txt && pytest` from the repository root.
