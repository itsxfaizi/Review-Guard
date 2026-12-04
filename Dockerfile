FROM python:3.13.18-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    REVIEWGUARD_BUNDLE=/opt/reviewguard/model

WORKDIR /opt/reviewguard/app

COPY requirements-serving.lock /tmp/requirements-serving.lock
RUN test -s /tmp/requirements-serving.lock \
    && python -m pip install --no-cache-dir --require-hashes -r /tmp/requirements-serving.lock \
    && find /usr/local/lib/python3.13/site-packages -type d \( -name tests -o -name test \) -prune -exec rm -rf {} + \
    && rm -rf /usr/local/lib/python3.13/site-packages/sklearn/datasets/data \
    && find /usr/local/lib/python3.13/site-packages -type d -name __pycache__ -prune -exec rm -rf {} +

COPY reviewguard ./reviewguard

RUN useradd --system --uid 10001 --create-home reviewguard \
    && chown -R reviewguard:reviewguard /opt/reviewguard

USER 10001:10001
EXPOSE 7860
CMD ["sh", "-c", "exec uvicorn reviewguard.api:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1 --no-proxy-headers --no-access-log"]
