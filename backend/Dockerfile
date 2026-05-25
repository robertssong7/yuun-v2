# Yuun v2 backend container — for Railway / any Docker host.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

# OpenCV / MediaPipe need libGL etc.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libsm6 libxext6 libxrender1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/ /app/
# bake the FaceLandmarker model into the image
RUN ls -la app/cv/models/face_landmarker.task || \
    (echo "missing face_landmarker.task — run download script before docker build" && exit 1)

# Apply local SQLite schema on first start; safe to re-run.
RUN python3 scripts/init_local_db.py --db /app/data/yuun.db || true

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
