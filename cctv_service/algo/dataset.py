import tensorflow as tf
from pathlib import Path

def create_dataset(data_dir: str, batch_size=32, img_size=(224, 224), validation_split=0.2):
    """
    TensorFlow Dataset 파이프라인 생성.
    디렉토리 구조:
        data_dir/
            Clear/
            Fog/
            Rain/
            ...
    """
    data_dir = Path(data_dir)
    if not data_dir.exists():
        print(f"[Dataset] Directory not found: {data_dir}")
        return None, None

    # 1. Training Set
    train_ds = tf.keras.utils.image_dataset_from_directory(
        data_dir,
        validation_split=validation_split,
        subset="training",
        seed=123,
        image_size=img_size,
        batch_size=batch_size
    )

    # 2. Validation Set
    val_ds = tf.keras.utils.image_dataset_from_directory(
        data_dir,
        validation_split=validation_split,
        subset="validation",
        seed=123,
        image_size=img_size,
        batch_size=batch_size
    )

    # 3. Optimization (Cache, Prefetch) & Augmentation
    normalization_layer = tf.keras.layers.Rescaling(1./255)
    
    # 논문 언급: Data Augmentation (Rotation, Shift, Zoom...)
    # 간단한 Augmentation 적용
    data_augmentation = tf.keras.Sequential([
        tf.keras.layers.RandomFlip("horizontal"),
        tf.keras.layers.RandomRotation(0.1),
        tf.keras.layers.RandomZoom(0.1),
    ])

    def preprocess(images, labels):
        images = normalization_layer(images)
        return images, labels

    train_ds = train_ds.map(lambda x, y: (data_augmentation(x, training=True), y))
    train_ds = train_ds.map(preprocess)
    val_ds = val_ds.map(preprocess)

    train_ds = train_ds.cache().prefetch(buffer_size=tf.data.AUTOTUNE)
    val_ds = val_ds.cache().prefetch(buffer_size=tf.data.AUTOTUNE)

    return train_ds, val_ds
