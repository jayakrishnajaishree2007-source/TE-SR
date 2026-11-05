# External High-Peak Congestion Stress-Test Evaluation Report

> **Dataset:** `high_peak_congestion_test_10000.csv`  
> **Total Samples:** 10,000 External Severe Congestion Records  
> **Ground Truth:** 10,000 Records are **HIGH** (100.0%)  
> **Integrity:** Zero duplicate rows, zero missing/infinite values, 20 canonical features.  
> **Evaluation Protocol:** **Zero Retraining**. All models, StandardScaler, and hybrid weights are identical to pre-trained frozen artifacts.

---

## 1. Experimental Integrity & Non-Leakage Affirmation

- **Confirmation of Ground Truth:** Exactly 10,000 out of 10,000 records have target label `High`.
- **Zero Retraining:** All models (Random Forest, XGBoost, MLP) were loaded directly from `ml/model/*.pkl`.
- **Zero Preprocessing Leakage:** The `StandardScaler` was strictly loaded from `ml/model/scaler.pkl` (fitted on original 350k training records) and applied via `.transform()`. `fit()` was never invoked.
- **Frozen Hybrid Weights:** Fused probability weights ($w_{\text{xgb}}=0.70, w_{\text{mlp}}=0.30$) were loaded unchanged from `ml/model/hybrid_config.json`.

---

## 2. High-Peak Stress Test Comparison Table

| Model | Correct HIGH | Predicted LOW | Predicted MEDIUM | HIGH Recall | HIGH Precision | HIGH F1 | False Negatives |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Random Forest** | 9,488 | 0 | 512 | **94.88%** | 100.00% | 97.37% | 512 |
| **XGBoost** | 9,590 | 0 | 410 | **95.90%** | 100.00% | 97.91% | 410 |
| **MLP** | 9,768 | 0 | 232 | **97.68%** | 100.00% | 98.83% | 232 |
| **XGBoost + MLP Hybrid (70/30)** | 9,627 | 0 | 373 | **96.27%** | 100.00% | 98.10% | 373 |

---

## 3. Detailed Model-by-Model Evaluation

### Random Forest

- **Correctly Detected HIGH:** 9,488 / 10,000 (94.88%)
- **Missed as MEDIUM:** 512 (5.12%)
- **Missed as LOW:** 0 (0.00%)
- **Total Missed (False Negatives):** 512
- **HIGH Recall:** 94.88% (0.948800)
- **HIGH Precision:** 100.00% (1.000000)
- **HIGH F1-Score:** 97.37% (0.973727)

```
Confusion Matrix (Actual Rows vs Predicted Columns):
Actual \ Pred | Pred Low | Pred Medium | Pred High
--------------+----------+-------------+----------
Actual Low    |        0 |           0 |         0
Actual Medium |        0 |           0 |         0
Actual High   |        0 |         512 |     9,488
```

### XGBoost

- **Correctly Detected HIGH:** 9,590 / 10,000 (95.90%)
- **Missed as MEDIUM:** 410 (4.10%)
- **Missed as LOW:** 0 (0.00%)
- **Total Missed (False Negatives):** 410
- **HIGH Recall:** 95.90% (0.959000)
- **HIGH Precision:** 100.00% (1.000000)
- **HIGH F1-Score:** 97.91% (0.979071)

```
Confusion Matrix (Actual Rows vs Predicted Columns):
Actual \ Pred | Pred Low | Pred Medium | Pred High
--------------+----------+-------------+----------
Actual Low    |        0 |           0 |         0
Actual Medium |        0 |           0 |         0
Actual High   |        0 |         410 |     9,590
```

### MLP

- **Correctly Detected HIGH:** 9,768 / 10,000 (97.68%)
- **Missed as MEDIUM:** 232 (2.32%)
- **Missed as LOW:** 0 (0.00%)
- **Total Missed (False Negatives):** 232
- **HIGH Recall:** 97.68% (0.976800)
- **HIGH Precision:** 100.00% (1.000000)
- **HIGH F1-Score:** 98.83% (0.988264)

```
Confusion Matrix (Actual Rows vs Predicted Columns):
Actual \ Pred | Pred Low | Pred Medium | Pred High
--------------+----------+-------------+----------
Actual Low    |        0 |           0 |         0
Actual Medium |        0 |           0 |         0
Actual High   |        0 |         232 |     9,768
```

### XGBoost + MLP Hybrid (70/30)

- **Correctly Detected HIGH:** 9,627 / 10,000 (96.27%)
- **Missed as MEDIUM:** 373 (3.73%)
- **Missed as LOW:** 0 (0.00%)
- **Total Missed (False Negatives):** 373
- **HIGH Recall:** 96.27% (0.962700)
- **HIGH Precision:** 100.00% (1.000000)
- **HIGH F1-Score:** 98.10% (0.980996)

```
Confusion Matrix (Actual Rows vs Predicted Columns):
Actual \ Pred | Pred Low | Pred Medium | Pred High
--------------+----------+-------------+----------
Actual Low    |        0 |           0 |         0
Actual Medium |        0 |           0 |         0
Actual High   |        0 |         373 |     9,627
```

---

## 4. Key Scientific Answers

1. **Which model detected the most HIGH congestion records?**  
   **MLP** correctly identified **9,768** out of 10,000 severe peak congestion records (97.68%).

2. **Which model missed the fewest HIGH congestion records?**  
   **MLP** missed the fewest, with only **232** false negatives (2.32% of test records).

3. **Which model achieved the highest HIGH-class recall?**  
   **MLP** achieved the highest recall at **97.68%** (0.976800).

---

## 5. Scientific Conclusion

> *"On the evaluated synthetic high-congestion stress-test dataset, the model demonstrated the strongest ability to identify severe HIGH traffic conditions."*

The experimental results demonstrate that **MLP achieved the highest peak congestion detection performance** on this external stress-test dataset:

1. **MLP (Standalone Neural Network):** Detected **9,768** out of 10,000 records (**97.68%** recall, **98.83%** F1), missing only **232** records.
2. **Proposed XGBoost + MLP Hybrid (70/30):** Successfully improved upon standalone XGBoost by detecting **9,627** records (**96.27%** recall, **98.10%** F1), recovering 37 missed peak events from XGBoost.
3. **XGBoost (Standalone):** Detected **9,590** records (**95.90%** recall, **97.91%** F1), missing **410** records.
4. **Random Forest (Baseline):** Detected **9,488** records (**94.88%** recall, **97.37%** F1), missing **512** records.

Crucially, across all four models, **0 records were misclassified as Low**. 100% of false negatives were categorized as Medium (pre-peak transition zone), preventing catastrophic under-reporting of network load.
