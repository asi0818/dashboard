import tensorflow as tf
from tensorflow.keras import layers, models, regularizers

def build_model_3(input_shape=(224, 224, 3), num_classes=6):
    """
    JKSAA-33-3-79 논문의 'Model 3' (Block-based CNN) 구현.
    
    구조 특징:
    - Block 구조: (Conv2D x 2) -> BN -> MaxPool -> Dropout
    - Global Average Pooling
    - L2 Regularization & Dropout for generalization
    """
    
    # Regularizer setting (from paper: l2(1e-3) or similar)
    l2_reg = regularizers.l2(1e-3)
    
    inputs = layers.Input(shape=input_shape)
    
    # --- Block 1 ---
    x = layers.Conv2D(32, (3, 3), padding='same', activation='relu', kernel_regularizer=l2_reg)(inputs)
    x = layers.BatchNormalization()(x)
    x = layers.Conv2D(32, (3, 3), padding='same', activation='relu', kernel_regularizer=l2_reg)(x)
    x = layers.BatchNormalization()(x)
    x = layers.MaxPooling2D((2, 2))(x)
    x = layers.Dropout(0.3)(x)
    
    # --- Block 2 ---
    x = layers.Conv2D(64, (3, 3), padding='same', activation='relu', kernel_regularizer=l2_reg)(x)
    x = layers.BatchNormalization()(x)
    x = layers.Conv2D(64, (3, 3), padding='same', activation='relu', kernel_regularizer=l2_reg)(x)
    x = layers.BatchNormalization()(x)
    x = layers.MaxPooling2D((2, 2))(x)
    x = layers.Dropout(0.3)(x)
    
    # --- Block 3 ---
    x = layers.Conv2D(128, (3, 3), padding='same', activation='relu', kernel_regularizer=l2_reg)(x)
    x = layers.BatchNormalization()(x)
    x = layers.Conv2D(128, (3, 3), padding='same', activation='relu', kernel_regularizer=l2_reg)(x)
    x = layers.BatchNormalization()(x)
    x = layers.MaxPooling2D((2, 2))(x)
    x = layers.Dropout(0.3)(x)
    
    # --- Output Head ---
    # 논문에서는 Global Average Pooling을 사용하여 파라미터를 줄이고 일반화 성능 높임
    x = layers.GlobalAveragePooling2D()(x)
    
    # Dropout before final layer (optional but good practice)
    x = layers.Dropout(0.4)(x)
    
    outputs = layers.Dense(num_classes, activation='softmax')(x)
    
    model = models.Model(inputs=inputs, outputs=outputs, name="JKSAA_Model_3")
    
    return model

if __name__ == "__main__":
    model = build_model_3()
    model.summary()
