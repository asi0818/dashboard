import numpy as np
from cctv_service.algo.inference import VisibilityEstimator

def test_inference():
    print("Initializing Estimator...")
    estimator = VisibilityEstimator()
    
    # Create dummy image (224, 224, 3)
    dummy_img = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    
    print("Running Prediction...")
    result = estimator.predict(dummy_img)
    
    print("-" * 30)
    print("Prediction Result:")
    print(result)
    print("-" * 30)
    print("Model Architecture created and Inference pipeline verified.")

if __name__ == "__main__":
    test_inference()
