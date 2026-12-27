import kagglehub

print("Initiating dataset download: ravikumargattu/network-traffic-dataset...")
path = kagglehub.dataset_download("ravikumargattu/network-traffic-dataset")
print("Path to dataset files:", path)

