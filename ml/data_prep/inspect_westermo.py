import zipfile
import os
import pandas as pd

base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data/westermo-network-traffic-dataset/data/reduced/flows")
for f in ["output_left.zip", "output_right.zip", "output_bottom.zip"]:
    zp = os.path.join(base, f)
    with zipfile.ZipFile(zp) as z:
        print(f"\n=== {f} contents ===")
        print(z.namelist()[:5])
        first_csv = [name for name in z.namelist() if name.endswith('.csv')][0]
        with z.open(first_csv) as csv_file:
            df = pd.read_csv(csv_file, nrows=5)
            print(f"Columns in {first_csv}:")
            print(df.columns.tolist())
            print(df.head(2))

