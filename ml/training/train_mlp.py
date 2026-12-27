#!/usr/bin/env python3
"""
MLP (Multi-Layer Perceptron) Training & Evaluation for Traffic Congestion Classification
Predicts: LOW / MEDIUM / HIGH traffic conditions (15-minute horizon)
Uses: 20 Selected Network Telemetry Features
"""

import os
import json
import time
import joblib
import numpy as np
import pandas as pd
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)

# 20 Authoritative Features in exact model order
FEATURE_ORDER = [
    "traffic_demand_mbps", "throughput_mbps", "bandwidth_mbps", "link_utilization_pct",
    "packet_rate_pps", "active_flow_count", "flow_duration_sec", "average_packet_size_bytes",
    "latency_ms", "rtt_ms", "jitter_ms", "packet_loss_pct", "tx_errors", "rx_errors",
    "dropped_packets", "queue_length_packets", "queue_size_bytes", "queue_utilization_pct",
    "queue_delay_ms", "traffic_growth_rate_pct"
]

CLASS_NAMES = ["LOW", "MEDIUM", "HIGH"]
LABEL_MAP = {"Low": 0, "Medium": 1, "High": 2, "LOW": 0, "MEDIUM": 1, "HIGH": 2}


def run_pipeline():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data_path = os.path.join(base_dir, "ml", "model", "prediction_output_stratified.csv")
    model_dir = os.path.join(base_dir, "ml", "model")

    print("======================================================================")
    print("  MLP (Multi-Layer Perceptron) - Network Traffic Classification")
    print("======================================================================")
    print(f"Loading dataset from: {data_path}")

    df = pd.read_csv(data_path)
    print(f"Dataset shape: {df.shape[0]} rows x {df.shape[1]} columns")

    # Target column extraction
    target_col = "actual_congestion_15min" if "actual_congestion_15min" in df.columns else "actual_future"
    y_raw = df[target_col].map(LABEL_MAP)
    X_raw = df[FEATURE_ORDER].copy()

    # Impute missing values with column medians if any
    medians = X_raw.median()
    X_clean = X_raw.fillna(medians)

    # Same 80/20 stratified split as existing benchmark
    X_train, X_test, y_train, y_test = train_test_split(
        X_clean, y_raw, test_size=0.20, random_state=42, stratify=y_raw
    )

    print(f"Train split: {len(X_train)} samples ({len(X_train)/len(df)*100:.1f}%)")
    print(f"Test split:  {len(X_test)} samples ({len(X_test)/len(df)*100:.1f}%)")
    print("\nClass distribution in Test Set:")
    for idx, cname in enumerate(CLASS_NAMES):
        count = int((y_test == idx).sum())
        print(f"  - {cname:6s}: {count:3d} ({count/len(y_test)*100:.1f}%)")

    # Scaling
    print("\nApplying StandardScaler...")
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # MLP Architecture
    print("\nInitializing MLPClassifier:")
    print("  hidden_layer_sizes = (64, 32)")
    print("  activation         = 'relu'")
    print("  solver             = 'adam'")
    print("  max_iter           = 500")
    print("  random_state       = 42")

    mlp = MLPClassifier(
        hidden_layer_sizes=(64, 32),
        activation="relu",
        solver="adam",
        max_iter=500,
        random_state=42
    )

    t0 = time.time()
    mlp.fit(X_train_scaled, y_train)
    training_time = time.time() - t0
    print(f"[SUCCESS] MLP training completed in {training_time:.3f} seconds (iterations: {mlp.n_iter_})")

    # Evaluation
    t_pred0 = time.time()
    y_pred = mlp.predict(X_test_scaled)
    y_prob = mlp.predict_proba(X_test_scaled)
    inference_time_ms = ((time.time() - t_pred0) / len(X_test)) * 1000.0

    acc = float(accuracy_score(y_test, y_pred))
    prec_macro = float(precision_score(y_test, y_pred, average="macro"))
    prec_weighted = float(precision_score(y_test, y_pred, average="weighted"))
    rec_macro = float(recall_score(y_test, y_pred, average="macro"))
    rec_weighted = float(recall_score(y_test, y_pred, average="weighted"))
    f1_macro = float(f1_score(y_test, y_pred, average="macro"))
    f1_weighted = float(f1_score(y_test, y_pred, average="weighted"))
    cm = confusion_matrix(y_test, y_pred).tolist()
    report_dict = classification_report(y_test, y_pred, target_names=CLASS_NAMES, output_dict=True)
    report_text = classification_report(y_test, y_pred, target_names=CLASS_NAMES, digits=4)

    print("\n======================================================================")
    print("                    ACTUAL MLP EVALUATION RESULTS")
    print("======================================================================")
    print(f"Accuracy:           {acc * 100:.2f}% ({acc:.4f})")
    print(f"Precision (Macro):  {prec_macro * 100:.2f}% ({prec_macro:.4f})")
    print(f"Precision (Weighted): {prec_weighted * 100:.2f}% ({prec_weighted:.4f})")
    print(f"Recall (Macro):     {rec_macro * 100:.2f}% ({rec_macro:.4f})")
    print(f"Recall (Weighted):  {rec_weighted * 100:.2f}% ({rec_weighted:.4f})")
    print(f"Macro F1-Score:     {f1_macro * 100:.2f}% ({f1_macro:.4f})")
    print(f"Weighted F1-Score:  {f1_weighted * 100:.2f}% ({f1_weighted:.4f})")
    print(f"Inference Latency:  {inference_time_ms:.4f} ms per sample")

    print("\n----------------------------------------------------------------------")
    print("Classification Report:")
    print("----------------------------------------------------------------------")
    print(report_text)

    print("----------------------------------------------------------------------")
    print("Confusion Matrix:")
    print("----------------------------------------------------------------------")
    print(f"{'Actual \\ Predicted':<20} | {'Pred LOW':<10} | {'Pred MEDIUM':<12} | {'Pred HIGH':<10}")
    print("-" * 62)
    for i, cname in enumerate(CLASS_NAMES):
        print(f"{'Actual ' + cname:<20} | {cm[i][0]:<10} | {cm[i][1]:<12} | {cm[i][2]:<10}")

    # Save artifacts
    mlp_model_path = os.path.join(model_dir, "mlp_congestion_15min.joblib")
    scaler_path = os.path.join(model_dir, "mlp_scaler.joblib")
    metrics_path = os.path.join(model_dir, "mlp_metrics.json")
    report_path = os.path.join(model_dir, "mlp_classification_report.json")

    joblib.dump(mlp, mlp_model_path)
    joblib.dump(scaler, scaler_path)
    print(f"\n[+] Saved MLP model to:   {mlp_model_path}")
    print(f"[+] Saved Scaler to:      {scaler_path}")

    metrics_payload = {
        "model_name": "Multi-Layer Perceptron (MLP)",
        "architecture": "MLPClassifier(hidden_layer_sizes=(64, 32), activation='relu', solver='adam')",
        "features_count": len(FEATURE_ORDER),
        "features": FEATURE_ORDER,
        "classes": CLASS_NAMES,
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "total_samples": len(df),
        "split_ratio": "80% Train / 20% Holdout Test (Stratified)",
        "random_state": 42,
        "max_iter": 500,
        "iterations_completed": int(mlp.n_iter_),
        "training_time_sec": round(training_time, 3),
        "inference_time_ms": round(inference_time_ms, 4),
        "accuracy": round(acc * 100.0, 2),
        "accuracy_raw": acc,
        "precision_macro": round(prec_macro * 100.0, 2),
        "precision_weighted": round(prec_weighted * 100.0, 2),
        "recall_macro": round(rec_macro * 100.0, 2),
        "recall_weighted": round(rec_weighted * 100.0, 2),
        "macro_f1": round(f1_macro * 100.0, 2),
        "weighted_f1": round(f1_weighted * 100.0, 2),
        "confusion_matrix": cm,
        "classification_report": report_dict
    }

    with open(metrics_path, "w") as f:
        json.dump(metrics_payload, f, indent=2)
    print(f"[+] Saved Metrics to:     {metrics_path}")

    with open(report_path, "w") as f:
        json.dump(report_dict, f, indent=2)
    print(f"[+] Saved Report JSON to: {report_path}")

    return metrics_payload


if __name__ == "__main__":
    run_pipeline()

