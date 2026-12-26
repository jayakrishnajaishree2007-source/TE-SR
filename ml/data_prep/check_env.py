#!/usr/bin/env python3
"""
Quick check of environment imports and test dataset loading
"""
import os
import sys
import json
import pickle
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, precision_recall_curve, auc

print("Imports successful!")
df = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data/network_traffic_testing_30000.csv"))
print("30k Dataset Loaded successfully!")
print(f"Shape: {df.shape}")
print("Class counts:")
print(df["congestion_level"].value_counts())

