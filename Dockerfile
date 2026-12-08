# PRISM hosted showcase (read-only): serves the UI + API over the recorded run.
# It does not run the generation pipeline; that needs Docker and Harbor locally.
FROM node:20-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home prism
WORKDIR /app
COPY backend/requirements-showcase.txt ./
RUN pip install --no-cache-dir -r requirements-showcase.txt
COPY --chown=prism backend/ backend/
COPY --chown=prism artifacts/ artifacts/
COPY --chown=prism --from=ui /ui/dist frontend/dist
RUN chown prism /app && mkdir -p data && chown prism data
USER prism
# Pinned baseline, used by the source viewer. Fetched by SHA and verified.
ARG CLICK_SHA=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
RUN git init -q data/repos/click \
 && cd data/repos/click \
 && git remote add origin https://github.com/pallets/click.git \
 && git fetch -q --depth 1 origin "$CLICK_SHA" \
 && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "$CLICK_SHA"
ENV PRISM_READ_ONLY=1 PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}"]
