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

`inference/quantum_model.py` holds two quantum classifiers, a quantum kernel SVM (10 qubits) and a quantum neural network
(8 qubits), run on a simulator written in NumPy. They appear on the Model Comparison page only and never steer traffic.
`training/train_quantum.py` trains and compares them. It needs JAX and PennyLane; the backend does not.

Each qubit gets one telemetry value or ratio, chosen by usefulness on the training rows only. The first version mixed all
20 values into 6 with PCA; its results are in `results/quantum/pca/` (commit ceaedca has the script), the current ones in
`results/quantum/selected/`. The peak-stress data is synthetic.

`training/evaluate_quantum_datasets.py` tests the same models on the external telemetry datasets (results in
`results/quantum/external/`). All results there except `westermo_context_*` come from the first version (commit ceaedca).
`westermo_context` adds what the whole network did in the last 10, 30 and 60 seconds: that is how misconfigurations
become visible, at the cost of more false alarms.

None of those datasets has a measured congestion label. In the `*_20_features.csv` files some features were calculated
from the label itself, so near-perfect scores on them do not show real-world accuracy.

`training/evaluate_quantum_network_traffic.py` trains on `network_traffic_train_70000.csv` and tests on the 15,000 final test
rows (results in `results/quantum/network_traffic/`). In that data two limits on link utilization (about 60% and 86%) already
give 98.9%, more than any trained model, so its scores say little about how well a model would do on real traffic.
