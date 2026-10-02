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
