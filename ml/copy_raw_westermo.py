import zipfile
import shutil
import os

dest = "/mnt/c/Users/jayak/Downloads/RAW_DATASETS"
base = "/home/jayakrishna/sr-project/ml/data/westermo-network-traffic-dataset/data/reduced/flows"

for f in ["output_bottom.zip", "output_left.zip", "output_right.zip"]:
    zp = os.path.join(base, f)
    with zipfile.ZipFile(zp) as z:
        z.extractall(dest)
        print(f"Extracted {f} to {dest}")

events_src = "/home/jayakrishna/sr-project/ml/data/westermo-network-traffic-dataset/data/events.txt"
shutil.copy(events_src, os.path.join(dest, "westermo_events.txt"))
print("Copied westermo_events.txt")

