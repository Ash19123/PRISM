FROM python:3.12-slim

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates patch less \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app/repo

# Baseline: https://github.com/pallets/click @ cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
RUN git init -q . \
    && git remote add origin https://github.com/pallets/click.git \
    && git fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
    && git checkout -q --detach FETCH_HEAD \
    && test "$(git rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" \
    && git config user.email prism@example.invalid \
    && git config user.name prism

RUN pip install -e . "pytest==8.4.1"
