FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DHANVANTARI_ENV=production \
    DHANVANTARI_HOST=0.0.0.0 \
    DHANVANTARI_ALLOW_REMOTE=1 \
    PORT=8000

WORKDIR /app
COPY requirements.txt requirements-postgresql.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt -r requirements-postgresql.txt
COPY . .
RUN mkdir -p /app/data && chmod +x /app/deploy/container-entrypoint.sh
EXPOSE 8000
ENTRYPOINT ["/app/deploy/container-entrypoint.sh"]
