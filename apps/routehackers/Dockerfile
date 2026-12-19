# syntax=docker/dockerfile:1.7
# Stage 1: frontend build (node is not in the runtime image). Runs on the build machine's own platform:
# the output is plain JS/CSS/HTML, so on Apple Silicon this stage is not emulated as linux/amd64.
FROM --platform=$BUILDPLATFORM node:22.11.0-alpine3.20 AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: python dependencies (wheels only, no compiler in the runtime image)
FROM python:3.12.8-slim-bookworm AS deps
WORKDIR /build
COPY backend/requirements.txt ./requirements.txt
# dev-only: pytest and httpx (TestClient) stay out of the runtime
RUN grep -v -E '^(pytest|httpx)==' requirements.txt > runtime.txt \
 && pip install --no-cache-dir --only-binary=:all: --prefix=/install -r runtime.txt

# Stage 3: runtime
FROM python:3.12.8-slim-bookworm
ENV PYTHONUTF8=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=deps /install /usr/local
COPY --chown=app:app backend/ ./backend/
COPY --chown=app:app registry/ ./registry/
COPY --chown=app:app data/demo.sqlite data/demo_prices.yaml ./data/
COPY --chown=app:app --from=frontend /build/frontend/dist ./frontend/dist
USER app
EXPOSE 8080
CMD ["uvicorn", "backend.api.main:app", "--host", "0.0.0.0", "--port", "8080"]
