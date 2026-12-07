import base64
import binascii
import json
import os
from io import BytesIO
from pathlib import Path

import numpy as np
import tensorflow as tf
from fastapi import FastAPI, Header, HTTPException
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel

ROOT = Path(__file__).parent
MODEL_PATH = Path(os.getenv("MODEL_PATH", ROOT / "models" / "road_waste_model.keras"))
CLASS_NAMES_PATH = Path(os.getenv("CLASS_NAMES_PATH", ROOT / "class_names.json"))
MIN_CONFIDENCE = float(os.getenv("MIN_CONFIDENCE", "0.70"))
MAX_IMAGE_BYTES = 5 * 1024 * 1024

with CLASS_NAMES_PATH.open(encoding="utf-8") as class_file:
    class_names = [name for _, name in sorted(json.load(class_file).items(), key=lambda item: int(item[0]))]

model = tf.keras.models.load_model(MODEL_PATH, compile=False)
if model.output_shape[-1] != len(class_names):
    raise RuntimeError("Model output count does not match class_names.json")

app = FastAPI(title="EfficientNet-B0 Report Image Verification", version="1.0.0")


class PredictionRequest(BaseModel):
    category: str
    image_base64: str


@app.get("/health")
def health():
    return {"status": "ok", "model": "EfficientNet-B0", "classes": class_names}


@app.post("/predict")
def predict(payload: PredictionRequest, x_api_key: str | None = Header(default=None)):
    expected_key = os.getenv("MODEL_API_KEY")
    if not expected_key or not x_api_key or x_api_key != expected_key:
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        image_bytes = base64.b64decode(payload.image_base64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="Invalid image encoding")
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image must be between 1 byte and 5 MB")

    try:
        with Image.open(BytesIO(image_bytes)) as image:
            image = image.convert("RGB").resize((224, 224), Image.Resampling.NEAREST)
            input_array = np.asarray(image, dtype=np.float32)
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="Could not read image")

    probabilities = model.predict(np.expand_dims(input_array, axis=0), verbose=0)[0]
    best_index = int(np.argmax(probabilities))
    confidence = float(probabilities[best_index])
    predicted_class = class_names[best_index]

    category = payload.category.strip().lower()
    if category == "road":
        is_relevant = predicted_class == "Broken Road"
    elif category == "garbage":
        is_relevant = predicted_class in {"Plastic Bottle", "paper", "trash"}
    else:
        is_relevant = None

    if is_relevant is None or confidence < MIN_CONFIDENCE:
        status = "needs_review"
        reason = f"Model prediction: {predicted_class} ({confidence:.0%}); manual review recommended."
    elif is_relevant:
        status = "verified"
        reason = f"Image classified as {predicted_class} ({confidence:.0%})."
    else:
        status = "not_relevant"
        reason = f"Image classified as {predicted_class} ({confidence:.0%}), which does not match {payload.category}."

    return {"status": status, "predicted_class": predicted_class, "confidence": confidence, "reason": reason}
