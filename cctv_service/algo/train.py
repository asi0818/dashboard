import tensorflow as tf
from cctv_service.algo.model import build_model_3
from cctv_service.algo.dataset import create_dataset
import os

def train_model(data_dir, epochs=20, batch_size=32, weights_path="cctv_service/weights/model_3_best.keras"):
    """
    모델 학습을 수행하는 메인 함수.
    """
    print(f"[Train] Starting training using data from {data_dir}...")
    
    # 1. Load Data
    train_ds, val_ds = create_dataset(data_dir, batch_size=batch_size)
    if train_ds is None:
        print("[Train] Failed to load dataset.")
        return

    # 2. Build Model
    model = build_model_3()
    
    # 3. Compile
    # 논문: Adam fluid learning rate or similar. Using standard Adam for now.
    model.compile(
        optimizer='adam',
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy']
    )
    
    model.summary()
    
    # 4. Callbacks (EarlyStopping, Checkpoint)
    callbacks = [
        tf.keras.callbacks.EarlyStopping(monitor='val_loss', patience=5, restore_best_weights=True),
        tf.keras.callbacks.ModelCheckpoint(filepath=weights_path, monitor='val_accuracy', save_best_only=True)
    ]
    
    # Ensure weights dir exists
    os.makedirs(os.path.dirname(weights_path), exist_ok=True)
    
    # 5. Train
    history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=epochs,
        callbacks=callbacks
    )
    
    print("[Train] Training complete.")
    return history

if __name__ == "__main__":
    # Example usage:
    # python -m cctv_service.algo.train --data_dir "C:/path/to/weather_dataset"
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_dir", type=str, required=True, help="Path to dataset directory (structure: Class/Image.jpg)")
    args = parser.parse_args()
    
    train_model(args.data_dir)
