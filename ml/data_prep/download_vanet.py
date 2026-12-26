import kagglehub

print("Initiating dataset download: ucimachinelearning/vanet-traffic-congestion-dataset...")
path = kagglehub.dataset_download("ucimachinelearning/vanet-traffic-congestion-dataset")
print("Path to dataset files:", path)

