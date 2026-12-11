# ==============================================================================
# Krushi Samruddhi Odisha AI — All-in-One Free Cloud Production Dockerfile
# Targets Hugging Face Spaces (Docker SDK, 16 GB RAM Free, Port 7860)
# Stage 1: Builds React 19 + Vite 8 Bilingual SPA with same-origin /api routing
# Stage 2: Runs Python 3.11 + CPU PyTorch + XGBoost + DQN + Flask/Gunicorn
# ==============================================================================

# ---------- Stage 1: Build Frontend SPA ----------
FROM node:20-alpine AS frontend-builder
WORKDIR /build/frontend

COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
ENV VITE_API_BASE_URL=/api
RUN npm run build

# ---------- Stage 2: Python Backend + AI + Built Frontend ----------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860 \
    FLASK_PORT=7860 \
    SERVE_FRONTEND=true \
    ALLOW_IFRAME_EMBED=true \
    MONGODB_DB_NAME=krushi_samruddhi_odisha \
    CORS_ORIGINS=* \
    TORCH_HOME=/tmp/torch_cache \
    MPLCONFIGDIR=/tmp/matplotlib \
    XDG_CACHE_HOME=/tmp/xdg_cache \
    FRONTEND_DIST_DIR=/app/PROJECT/frontend/dist

# Native libraries for Shapely, pyproj, GeoPandas, Pillow, and TLS certificates
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        libgeos-dev \
        libproj-dev \
        proj-data \
        proj-bin \
        gcc \
        g++ \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (required by Hugging Face Spaces UID 1000)
RUN useradd -m -u 1000 appuser

WORKDIR /app/PROJECT

# Install CPU-only PyTorch & TorchVision first (saves ~2.2 GB vs CUDA wheels)
RUN pip install --upgrade pip && \
    pip install --index-url https://download.pytorch.org/whl/cpu \
        "torch>=2.2.0" "torchvision>=0.17.0"

# Install remaining backend dependencies without replacing CPU PyTorch
COPY backend/requirements.txt ./backend/requirements.txt
RUN grep -viE "^(torch|torchvision)" backend/requirements.txt > /tmp/req_nocuda.txt && \
    pip install -r /tmp/req_nocuda.txt && \
    rm -f /tmp/req_nocuda.txt

# Copy backend source, GIS caches, trained ML/RL/DL artifacts, and built SPA
COPY backend/ ./backend/
COPY ml/ ./ml/
COPY --from=frontend-builder /build/frontend/dist ./frontend/dist

# Ensure cache and upload directories exist and are owned by non-root user
RUN mkdir -p /app/DATASETS/GIS/ODISHA /tmp/torch_cache /tmp/matplotlib /tmp/xdg_cache \
        /app/PROJECT/backend/uploads && \
    chown -R appuser:appuser /app /tmp/torch_cache /tmp/matplotlib /tmp/xdg_cache

USER appuser
WORKDIR /app/PROJECT/backend

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=10s --start-period=45s --retries=3 \
    CMD curl -fsS http://127.0.0.1:7860/api/health || exit 1

# Single multi-threaded worker shares loaded PyTorch/XGBoost/DQN models in RAM efficiently
CMD ["gunicorn", "--workers", "1", "--threads", "4", "--bind", "0.0.0.0:7860", "--timeout", "180", "app:app"]
