import zipfile, os, pandas as pd

base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data/westermo-network-traffic-dataset/data/reduced/flows")
for f in ["output_left.zip", "output_right.zip", "output_bottom.zip"]:
    zp = os.path.join(base, f)
    with zipfile.ZipFile(zp) as z:
        first_csv = [name for name in z.namelist() if name.endswith('.csv')][0]
        with z.open(first_csv) as csv_file:
            df = pd.read_csv(csv_file)
            print(f"{first_csv}: {len(df):,} rows x {len(df.columns)} columns")
            print("NST_M_Label counts:\n", df['NST_M_Label'].value_counts())
            print("IT_M_Label counts:\n", df['IT_M_Label'].value_counts())

