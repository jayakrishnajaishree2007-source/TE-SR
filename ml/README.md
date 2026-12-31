# Congestion models

Research code and saved models for classifying link congestion as LOW, MEDIUM or HIGH from 20 telemetry features.
The backend loads its congestion models from `ml/model/`. The link-failure and SLA-risk models are separate and live in
[`backend/intent_engine/ml`](../backend/intent_engine/ml).

| Folder | Contents |
|---|---|
| `data/` | Training, validation and test sets |
| `data_prep/` | Download, inspect, extract and calibrate datasets |
| `training/` | Training pipelines for XGBoost, Random Forest, MLP and the hybrids |
| `evaluation/` | Benchmarks of the saved models on each test set |
| `inference/` | Reusable hybrid XGBoost + MLP predictors |
| `model/` | Saved models, scalers and their metrics (loaded by the backend) |
| `results/` | Metrics, confusion matrices and charts |
| `reports/` | Written reports and the scripts that build the paper and its figures |

Run scripts from the repository root, for example `python ml/training/train_100k_dataset.py`. Training scripts overwrite
files in `ml/model/`, which the backend uses. Some scripts need public datasets that are not stored here: the
`data_prep/download_*.py` scripts fetch those from Kaggle.

`backend/main.py` imports `training/train_upgraded_pipeline.py`, and a saved model refers to that module by name, so keep the
file name if you move it. The `15min` in some model file names is historical: these models classify the current level and
do not forecast a fixed time ahead.

## Quantum models (research)

`inference/quantum_model.py` holds two quantum classifiers, a quantum kernel SVM and a quantum neural network, run on a
6-qubit simulator written in NumPy. They appear on the Model Comparison page only and never steer traffic.
`training/train_quantum.py` trains and compares them, and needs PennyLane; the backend does not.

`training/evaluate_quantum_datasets.py` tests the same models on the external telemetry datasets (results in
`results/quantum/external/`). None of those datasets has a measured congestion label. In the `*_20_features.csv` files
some features were calculated from the label itself, so near-perfect scores on them do not show real-world accuracy.
