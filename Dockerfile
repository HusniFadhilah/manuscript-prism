FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-ind fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/prism ./backend/prism
COPY --from=web /web/out ./frontend/out
COPY --chmod=755 docker-entrypoint.sh /usr/local/bin/prism-start
RUN useradd --system --uid 10001 prism && mkdir /data && chown prism: /data
ENV PRISM_DATA_DIR=/data PRISM_STATIC_DIR=/app/frontend/out PRISM_OCR_LANG=eng+ind PYTHONUNBUFFERED=1 \
    PRISM_REQUIRE_PASSWORD=1
EXPOSE 8000
HEALTHCHECK CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'))"
WORKDIR /app/backend
# Starts as root only to fix volume ownership; the server itself runs as "prism".
CMD ["prism-start"]
