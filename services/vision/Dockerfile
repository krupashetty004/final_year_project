FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-kan tesseract-ocr-hin tesseract-ocr-tel && rm -rf /var/lib/apt/lists/*
COPY services/vision/requirements-onnx.txt ./
RUN pip install --no-cache-dir -r requirements-onnx.txt
COPY services/vision/*.py ./
RUN useradd --system --uid 10001 --create-home retail
USER retail
EXPOSE 8001
CMD ["python","-m","uvicorn","main:app","--host","0.0.0.0","--port","8001","--no-access-log"]
