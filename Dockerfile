FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    NOSTOS_DATA_DIR=/data \
    APP_BIND=0.0.0.0

WORKDIR /app

COPY pyproject.toml ./
COPY nostos ./nostos
COPY web ./web
RUN pip install --upgrade pip && pip install .

VOLUME ["/data"]
EXPOSE 7300

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import httpx,os; httpx.get(f'http://127.0.0.1:{os.getenv(\"APP_PORT\",\"7300\")}/health').raise_for_status()"

CMD ["nostos"]
