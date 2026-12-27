import os
import pandas as pd
import numpy as np

path = os.path.expanduser("~/.cache/kagglehub/datasets/ravikumargattu/network-traffic-dataset/versions/2/Midterm_53_group.csv")

print(f"Reading sample from {path}...")
df = pd.read_csv(path, nrows=50000)
print("Columns:", df.columns.tolist())
print("\nFirst 5 rows:")
print(df.head())

print("\nSummary:")
print(f"Time min: {df['Time'].min()}, max: {df['Time'].max()}")
print(f"Length min: {df['Length'].min()}, max: {df['Length'].max()}, mean: {df['Length'].mean():.1f}")
print("Protocols:\n", df['Protocol'].value_counts().head(10))
print("Info sample:\n", df['Info'].head(10))

