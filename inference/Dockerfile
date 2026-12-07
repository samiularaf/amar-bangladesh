FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py class_names.json road_waste_metadata.json ./
COPY models/road_waste_model.keras ./models/road_waste_model.keras

ENV MODEL_PATH=/app/models/road_waste_model.keras
ENV CLASS_NAMES_PATH=/app/class_names.json
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
