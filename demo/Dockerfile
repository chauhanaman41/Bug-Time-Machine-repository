FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp

RUN groupadd --gid 10001 btm && useradd --uid 10001 --gid 10001 --no-create-home btm

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /app/requirements.txt
COPY btm/ /app/btm/
COPY demo/ /app/demo/

USER 10001:10001
ENTRYPOINT ["python", "-m", "demo.worker"]
