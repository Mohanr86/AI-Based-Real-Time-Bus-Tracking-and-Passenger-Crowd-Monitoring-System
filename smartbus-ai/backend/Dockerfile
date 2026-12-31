FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir -r requirements.txt
COPY alembic.ini .
COPY backend backend
COPY ai_engine ai_engine
CMD ["sh","-c","alembic upgrade head && exec uvicorn backend.app.main:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
COPY scripts scripts
COPY iot/bridge.py iot/bridge.py
