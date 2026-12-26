# Peak-Stress Network Traffic Congestion ML Evaluation Report (500,000 Records)

> **Experimental Environment:** Strict 3-Stage Holdout Pipeline (350k Training $\rightarrow$ 75k Validation Tuning $\rightarrow$ 75k Independent Final Test)  
> **Target:** `congestion_level` (`Low`, `Medium`, `High`)  
> **Distribution:** Peak-Focused ($\sim 10\%$ Low, $\sim 30\%$ Medium, $\sim 60\%$ High)  
> **Features:** 20 Selected Network Telemetry Metrics

---

## 1. Important Scientific Limitation & Provenance Statement

> [!IMPORTANT]
> **Dataset Provenance & Scope:**  
> This dataset comprises **500,000 synthetic, scenario-based stress-test records** generated to simulate peak traffic surges, queue buildup, link saturation, and buffer exhaustion across modern IP/MPLS and enterprise networks. It must **NOT** be described as 500,000 independently captured physical hardware measurements.
> 
> Furthermore, in strict adherence to rigorous network engineering terminology, this model performs **"proactive identification of rising and high traffic conditions based on observed network traffic characteristics"**. It does **NOT** claim unsupported fixed-horizon forecasting (e.g. "predicting exactly 15 minutes into the future"), because the dataset records represent instantaneous traffic states rather than timestamped sequential time-series autoregressions.

---

## 2. Dataset Verification & Preprocessing Summary

### Record Count & Schema Verification
- **Training Set:** `peak_stress_train_350000.csv` — **350,000 records** (70.0%)
- **Validation Set:** `peak_stress_validation_75000.csv` — **75,000 records** (15.0%)
- **Final Test Set:** `peak_stress_final_test_75000.csv` — **75,000 records** (15.0%)
- **Total Samples:** **500,000 records**
- **Data Integrity:** Exactly 20 feature columns in identical order; 0 null values, 0 infinite values, 0 duplicate feature rows across all splits.

### 20 Input Telemetry Features
1. `traffic_demand_mbps`
2. `throughput_mbps`
3. `bandwidth_mbps`
4. `link_utilization_pct`
5. `packet_rate_pps`
6. `active_flow_count`
7. `flow_duration_sec`
8. `average_packet_size_bytes`
9. `latency_ms`
10. `rtt_ms`
11. `jitter_ms`
12. `packet_loss_pct`
13. `tx_errors`
14. `rx_errors`
15. `dropped_packets`
16. `queue_length_packets`
17. `queue_size_bytes`
18. `queue_utilization_pct`
19. `queue_delay_ms`
20. `traffic_growth_rate_pct`

### Class Distribution Across Splits

| Split | Low (Baseline) | Medium (Pre-Peak Transition) | High (Sustained Peak) | Total Records | Low % | Medium % | High % |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Training** | 35,000 | 105,000 | 210,000 | **350,000** | 10.00% | 30.00% | 60.00% |
| **Validation** | 7,500 | 22,500 | 45,000 | **75,000** | 10.00% | 30.00% | 60.00% |
| **Final Test** | 7,500 | 22,500 | 45,000 | **75,000** | 10.00% | 30.00% | 60.00% |
| **Total** | **50,000** | **150,000** | **300,000** | **500,000** | **10.00%** | **30.00%** | **60.00%** |

### Zero-Leakage Preprocessing
- **Random Forest:** Evaluated directly on unscaled features.
- **XGBoost:** Evaluated directly on unscaled features using histogram-based splitting (`tree_method='hist'`).
- **MLP Neural Network:** Requires standardized features. `StandardScaler` was fitted strictly on `X_train` ($N=350,000$) and transformed onto `X_validation` and `X_test`.

---

## 3. Validation Results & Hybrid Weight Optimization (75,000 Samples)

The validation dataset was used exclusively for hyperparameter confirmation and probability fusion grid search.

### Individual Models on Validation Data

| Model | Accuracy | Macro Precision | Macro Recall | Macro F1 | Weighted F1 |
|---|---:|---:|---:|---:|---:|
| **Random Forest (Baseline)** | 96.37% | 96.83% | 96.95% | 96.89% | 96.37% |
| **XGBoost** | 96.81% | 97.51% | 97.02% | 97.26% | 96.79% |
| **MLP Neural Network** | 96.69% | 97.30% | 96.95% | 97.12% | 96.68% |

### Hybrid Grid Search on Validation Data

$$P_{\text{final}} = (w_{\text{xgb}} \times P_{\text{xgb}}) + (w_{\text{mlp}} \times P_{\text{mlp}})$$

| Configuration | Accuracy | Macro Precision | Macro Recall | Macro F1 | Weighted F1 |
|---|---:|---:|---:|---:|---:|
| XGB 100% + MLP 0% | 96.81% | 97.51% | 97.02% | 97.26% | 96.79% |
| XGB 90% + MLP 10% | 96.82% | 97.52% | 97.04% | 97.27% | 96.81% |
| XGB 85% + MLP 15% | 96.82% | 97.52% | 97.04% | 97.27% | 96.81% |
| XGB 80% + MLP 20% | 96.84% | 97.53% | 97.05% | 97.28% | 96.82% |
| XGB 75% + MLP 25% | 96.85% | 97.54% | 97.08% | 97.30% | 96.84% |
| **XGB 70% + MLP 30%** | **96.87%** | **97.56%** | **97.09%** | **97.32%** | **96.86%** |
| XGB 65% + MLP 35% | 96.86% | 97.54% | 97.09% | 97.31% | 96.85% |
| XGB 60% + MLP 40% | 96.87% | 97.55% | 97.10% | 97.31% | 96.86% |
| XGB 55% + MLP 45% | 96.87% | 97.53% | 97.09% | 97.30% | 96.86% |
| XGB 50% + MLP 50% | 96.85% | 97.50% | 97.08% | 97.29% | 96.84% |
| XGB 40% + MLP 60% | 96.81% | 97.46% | 97.04% | 97.24% | 96.80% |
| XGB 30% + MLP 70% | 96.79% | 97.42% | 97.02% | 97.21% | 96.78% |
| XGB 20% + MLP 80% | 96.77% | 97.39% | 97.01% | 97.20% | 96.76% |
| XGB 10% + MLP 90% | 96.74% | 97.36% | 96.99% | 97.17% | 96.73% |
| XGB 0% + MLP 100% | 96.69% | 97.30% | 96.95% | 97.12% | 96.68% |

> [!NOTE]
> **Frozen Hybrid Configuration:**  
> The **XGBoost 70% + MLP 30%** ensemble ($w_{\text{xgb}}=0.70, w_{\text{mlp}}=0.30$) achieved the highest validation Macro F1 ($97.32\%$) and validation Accuracy ($96.87\%$). This exact configuration was frozen before evaluating on the final test set.

---

## 4. Final Test Results (75,000 Independent Samples)

### 1. Random Forest Classifier (Baseline Comparison)
- **Accuracy:** 96.39% (0.963947)
- **Macro Precision:** 96.85% | **Macro Recall:** 97.02% | **Macro F1:** 96.93%
- **Weighted Precision:** 96.41% | **Weighted Recall:** 96.39% | **Weighted F1:** 96.40%

```
Classification Report:
              precision    recall  f1-score   support
         Low     0.9972    0.9977    0.9975      7500
      Medium     0.9352    0.9453    0.9402     22500
        High     0.9730    0.9676    0.9703     45000
    accuracy                         0.9639     75000
   macro avg     0.9685    0.9702    0.9693     75000
weighted avg     0.9641    0.9639    0.9640     75000

Confusion Matrix:
Actual \ Pred   |   Pred Low |  Pred Medium |  Pred High
----------------+------------+--------------+-----------
Actual Low      |      7,483 |           17 |          0
Actual Medium   |         21 |       21,269 |      1,210
Actual High     |          0 |        1,456 |     43,544
```

---

### 2. XGBoost Classifier (Primary Tree Model)
- **Accuracy:** 96.78% (0.967787)
- **Macro Precision:** 97.45% | **Macro Recall:** 97.04% | **Macro F1:** 97.24%
- **Weighted Precision:** 96.77% | **Weighted Recall:** 96.78% | **Weighted F1:** 96.77%

```
Classification Report:
              precision    recall  f1-score   support
         Low     0.9977    0.9983    0.9980      7500
      Medium     0.9587    0.9328    0.9456     22500
        High     0.9672    0.9802    0.9737     45000
    accuracy                         0.9678     75000
   macro avg     0.9745    0.9704    0.9724     75000
weighted avg     0.9677    0.9678    0.9677     75000

Confusion Matrix:
Actual \ Pred   |   Pred Low |  Pred Medium |  Pred High
----------------+------------+--------------+-----------
Actual Low      |      7,487 |           13 |          0
Actual Medium   |         17 |       20,989 |      1,494
Actual High     |          0 |          892 |     44,108
```

---

### 3. MLP Neural Network Classifier
- **Accuracy:** 96.70% (0.966987)
- **Macro Precision:** 97.33% | **Macro Recall:** 97.01% | **Macro F1:** 97.16%
- **Weighted Precision:** 96.69% | **Weighted Recall:** 96.70% | **Weighted F1:** 96.69%

```
Classification Report:
              precision    recall  f1-score   support
         Low     0.9972    0.9977    0.9975      7500
      Medium     0.9548    0.9342    0.9444     22500
        High     0.9679    0.9783    0.9731     45000
    accuracy                         0.9670     75000
   macro avg     0.9733    0.9701    0.9716     75000
weighted avg     0.9669    0.9670    0.9669     75000

Confusion Matrix:
Actual \ Pred   |   Pred Low |  Pred Medium |  Pred High
----------------+------------+--------------+-----------
Actual Low      |      7,483 |           17 |          0
Actual Medium   |         21 |       21,019 |      1,460
Actual High     |          0 |          978 |     44,022
```

---

### 4. Proposed XGBoost + MLP Hybrid Ensemble (70% / 30%)
- **Accuracy:** **96.83%** (0.968307)
- **Macro Precision:** **97.49%** | **Macro Recall:** **97.10%** | **Macro F1:** **97.29%**
- **Weighted Precision:** **96.82%** | **Weighted Recall:** **96.83%** | **Weighted F1:** **96.82%**

```
Classification Report:
              precision    recall  f1-score   support
         Low     0.9977    0.9984    0.9981      7500
      Medium     0.9588    0.9345    0.9465     22500
        High     0.9680    0.9802    0.9741     45000
    accuracy                         0.9683     75000
   macro avg     0.9749    0.9710    0.9729     75000
weighted avg     0.9682    0.9683    0.9682     75000

Confusion Matrix:
Actual \ Pred   |   Pred Low |  Pred Medium |  Pred High
----------------+------------+--------------+-----------
Actual Low      |      7,488 |           12 |          0
Actual Medium   |         17 |       21,027 |      1,456
Actual High     |          0 |          892 |     44,108
```

---

## 5. Comprehensive Comparison & Head-to-Head Evaluation

### Master Comparison Table (Actual Calculated Results)

| Model | Accuracy | Macro Precision | Macro Recall | Macro F1 | Weighted F1 |
|---|---:|---:|---:|---:|---:|
| **Random Forest (Baseline)** | 96.39% | 96.85% | 97.02% | 96.93% | 96.40% |
| **XGBoost** | 96.78% | 97.45% | 97.04% | 97.24% | 96.77% |
| **MLP Neural Network** | 96.70% | 97.33% | 97.01% | 97.16% | 96.69% |
| **XGBoost + MLP Hybrid (70/30)** | **96.83%** | **97.49%** | **97.10%** | **97.29%** | **96.82%** |

### High-Precision Comparison (6 Decimal Places)

| Model | Accuracy | Macro F1 | Weighted F1 | Macro Precision | Macro Recall |
|---|---:|---:|---:|---:|---:|
| **Random Forest** | 0.963947 | 0.969332 | 0.963994 | 0.968465 | 0.970222 |
| **XGBoost** | 0.967787 | 0.972415 | 0.967673 | 0.974546 | 0.970430 |
| **MLP** | 0.966987 | 0.971633 | 0.966893 | 0.973301 | 0.970059 |
| **XGBoost + MLP Hybrid** | **0.968307** | **0.972881** | **0.968201** | **0.974853** | **0.971037** |

### Head-to-Head: Standalone XGBoost vs. Proposed XGBoost + MLP Hybrid

| Metric | Standalone XGBoost | Hybrid (70% / 30%) | Difference ($\Delta$) | Winner |
|---|---:|---:|---:|---|
| **Accuracy** | 96.7787% | 96.8307% | **+0.0520%** (+39 samples) | **HYBRID ✓** |
| **Macro Precision** | 97.4546% | 97.4853% | **+0.0307%** | **HYBRID ✓** |
| **Macro Recall** | 97.0430% | 97.1037% | **+0.0607%** | **HYBRID ✓** |
| **Macro F1-Score** | 97.2415% | 97.2881% | **+0.0466%** | **HYBRID ✓** |
| **Weighted Precision** | 96.7716% | 96.8234% | **+0.0519%** | **HYBRID ✓** |
| **Weighted Recall** | 96.7787% | 96.8307% | **+0.0520%** | **HYBRID ✓** |
| **Weighted F1-Score** | 96.7673% | 96.8201% | **+0.0529%** | **HYBRID ✓** |

**Head-to-Head Outcome:**  
The **XGBoost + MLP Hybrid wins 7 out of 7 metrics** on this peak-stress scenario dataset.

---

## 6. Proactive Traffic Analysis & Feature Importance

### Telemetry Feature Ranking by Information Gain

| Rank | Feature | XGBoost Importance (%) | Random Forest Importance (%) | Primary Operational Role |
|:---:|---|---:|---:|---|
| **1** | `queue_utilization_pct` | **20.01%** | 15.66% | Buffer occupancy saturation trigger |
| **2** | `active_flow_count` | **19.80%** | 15.27% | Concurrent traffic multiplexing stress |
| **3** | `latency_ms` | **19.78%** | 7.40% | Queuing-induced one-way delay degradation |
| **4** | `jitter_ms` | **10.96%** | 8.12% | Packet inter-arrival variance under burst load |
| **5** | `queue_length_packets` | **9.00%** | 9.66% | Instantaneous buffer packet queue depth |
| **6** | `rtt_ms` | **4.47%** | 4.44% | Closed-loop transport latency feedback |
| **7** | `traffic_growth_rate_pct` | **3.90%** | 1.50% | Early rate-of-change surging indicator |
| **8** | `link_utilization_pct` | **2.77%** | 14.08% | Raw bandwidth saturation metric |
| **9** | `bandwidth_mbps` | **1.89%** | 0.04% | Physical link capacity baseline |
| **10** | `packet_loss_pct` | **1.80%** | 2.07% | Tail drop / congestion packet drop fraction |
| **11** | `queue_delay_ms` | **1.65%** | 6.48% | Per-hop buffer delay component |
| **12** | `dropped_packets` | **1.29%** | 5.06% | Aggregate packet discard count |
| **13** | `traffic_demand_mbps` | **0.96%** | 1.35% | Ingress offered load volume |
| **14** | `throughput_mbps` | **0.90%** | 1.74% | Egress served traffic rate |
| **15** | `rx_errors` | **0.15%** | 0.52% | Physical layer receive frame errors |
| **16** | `queue_size_bytes` | **0.14%** | 5.44% | Queue memory footprint |
| **17** | `tx_errors` | **0.14%** | 0.86% | Physical layer transmit overrun errors |
| **18** | `flow_duration_sec` | **0.13%** | 0.09% | Flow lifecycle duration |
| **19** | `average_packet_size_bytes` | **0.13%** | 0.10% | MTU / packet distribution sizing |
| **20** | `packet_rate_pps` | **0.13%** | 0.12% | Packet processing rate per second |

### Engineering Interpretation of Traffic States
1. **Low Traffic ($\approx 10\%$ of data):**  
   Characterized by low `queue_utilization_pct` ($<15\%$), nominal latency, and zero dropped packets. All models achieve near-perfect classification ($>99.7\%$ precision and recall).
2. **Medium Traffic ($\approx 30\%$ of data) — Transition & Pre-Peak State:**  
   `traffic_growth_rate_pct` surges while `queue_utilization_pct` begins climbing into the $40\%\text{--}70\%$ range, even when packet loss remains low ($<0.5\%$). This transition zone is the most challenging for classification; standalone XGBoost misclassified 1,494 Medium samples as High, whereas the Hybrid corrected 38 of these edge cases due to the smooth continuous probability estimates of the MLP.
3. **High Traffic ($\approx 60\%$ of data) — Severe Peak & Saturation State:**  
   `queue_utilization_pct` exceeds $85\%$, `latency_ms` and `jitter_ms` spike sharply, and queue delay causes packet discards. Both XGBoost and the Hybrid achieve $>98.0\%$ recall on High traffic, ensuring that severe congestion is caught reliably.

---

## 7. Final Model Ranking & Scientific Conclusions

### Model Ranking (Independent Final Test Performance)
- 🥇 **Best Model: XGBoost + MLP Hybrid (70% / 30%)**  
  - Accuracy: **96.83%** | Macro F1: **97.29%** | Weighted F1: **96.82%**
- 🥈 **Second-Best Model: Standalone XGBoost**  
  - Accuracy: **96.78%** | Macro F1: **97.24%** | Weighted F1: **96.77%**
- 🥉 **Third-Best Model: MLP Neural Network**  
  - Accuracy: **96.70%** | Macro F1: **97.16%** | Weighted F1: **96.69%**
- **4th Place: Random Forest (Baseline)**  
  - Accuracy: **96.39%** | Macro F1: **96.93%** | Weighted F1: **96.40%**

### Scientific Conclusion Principle
> *"The best-performing model is selected for this specific dataset and experimental environment based on the reported evaluation metrics. This does not imply universal superiority across all network traffic datasets."*

### Key Experimental Insights
1. **Validation-Guided Ensemble Optimization Works:** Unlike balanced datasets where a weaker neural network can degrade boosting performance, in this peak-stressed scenario the MLP neural network achieved a very competitive individual accuracy ($96.70\%$). Fusing its smooth posterior probabilities ($30\%$) with XGBoost's discrete axis-aligned partitions ($70\%$) provided slight complementary regularization along the complex decision boundary between `Medium` and `High` traffic.
2. **Measurable But Modest Margin:** The hybrid's advantage is $+0.052\%$ accuracy and $+0.047\%$ Macro F1 (39 additional correctly classified samples out of 75,000). While statistically consistent across all 7 evaluation dimensions, network operators must weigh whether this marginal gain justifies the additional latency and infrastructure overhead of maintaining dual inference pipelines and feature scalers in high-speed hardware data planes.

