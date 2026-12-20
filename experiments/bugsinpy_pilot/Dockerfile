ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}

ARG EXTRA_PKGS=""

RUN groupadd -g 10001 btm && useradd -u 10001 -g 10001 -M -s /usr/sbin/nologin btm
WORKDIR /app

RUN if [ -n "$EXTRA_PKGS" ]; then pip install --no-cache-dir $EXTRA_PKGS; fi

COPY target /app/target
COPY worker_harness.py /app/worker_harness.py

ENV PYTHONPATH=/app/target \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp

USER 10001:10001
ENTRYPOINT ["python", "/app/worker_harness.py"]
