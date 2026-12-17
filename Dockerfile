FROM python:3.12-slim

ARG INSTALL_LOCAL_WHISPER=0

WORKDIR /app

COPY requirements.txt requirements.cloud.txt ./
RUN if [ "$INSTALL_LOCAL_WHISPER" = "1" ]; then \
      pip install --no-cache-dir -r requirements.txt; \
    else \
      pip install --no-cache-dir -r requirements.cloud.txt; \
    fi

COPY app ./app
COPY static ./static

ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --ws-ping-interval 30 --ws-ping-timeout 45"]
