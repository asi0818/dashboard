import numpy as np
import tensorflow as tf
import cv2
from pathlib import Path
from cctv_service.algo.model import build_model_3
from cctv_service.algo.classes import WeatherClass, map_weather_to_visibility_range, VisibilityRange

class VisibilityEstimator:
    def __init__(self, weights_path: str = None):
        self.model = build_model_3()
        self.class_names = [
            WeatherClass.CLEAR.value,
            WeatherClass.FOG.value,
            WeatherClass.RAIN.value,
            WeatherClass.RAINFOG.value,
            WeatherClass.SNOW.value,
            WeatherClass.SNOWFOG.value
        ]
        
        if weights_path and Path(weights_path).exists():
            print(f"[Algo] Loading weights from {weights_path}...")
            self.model.load_weights(weights_path)
        else:
            print("[Algo] No weights found. Using initialized model (Random weights).")
            
    def predict(self, image: np.ndarray) -> dict:
        """
        이미지를 입력받아 날씨 클래스와 추정 시정 범위(Range)를 반환합니다.
        Output: { 'class': str, 'confidence': float, 'visibility_range': str }
        """
        if image is None:
            return None
            
        # Preprocess
        img_resized = cv2.resize(image, (224, 224))
        img_norm = img_resized.astype("float32") / 255.0
        img_batch = np.expand_dims(img_norm, axis=0)
        
        # Inference
        probs = self.model.predict(img_batch, verbose=0)[0]
        
        # Determine Class
        idx = np.argmax(probs)
        # Handle index out of bound saftety if model output size differs
        if idx >= len(self.class_names):
             pred_class = "Unknown"
        else:
             pred_class = self.class_names[idx]
             
        confidence = float(probs[idx])
        
        # Map to Visibility Range
        vis_range = map_weather_to_visibility_range(pred_class, confidence)
        
        return {
            "weather_class": pred_class,
            "confidence": confidence,
            "visibility_range": vis_range.value,
            "raw_probs": probs.tolist()
        }
