FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY config ./config
COPY scripts ./scripts

RUN mkdir -p /app/data/inbox /app/data/papers /app/data/extracted /app/data/db /app/data/logs /app/data/manifests

CMD ["python", "-m", "app.main"]
