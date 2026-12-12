# Free 24×7 Cloud Deployment Guide
## Recommended Split Stack: Vercel (Frontend) + Render (Backend) + MongoDB Atlas

This repository is pre-configured for **Vercel (React 19 + Vite 8 SPA)** + **Render (Flask + PyMongo + AI Docker API)** + **MongoDB Atlas (`MongoDB 8.0`, AWS Mumbai)** — plus an optional all-in-one Hugging Face Spaces Docker fallback (`Dockerfile`, 16 GB RAM Free).

---

## Architecture Overview

```text
Browser (Odia / English UI)
   │
   ▼ HTTPS (Global CDN + SPA Routing via frontend/vercel.json)
Vercel Frontend  (Root Directory: frontend)
   │  VITE_API_BASE_URL = https://<your-render-service>.onrender.com/api
   ▼ HTTPS REST API (CORS enabled)
Render Backend   (render.yaml + Dockerfile.render, Port 10000, Lazy ML Loading)
   │  MONGODB_URI = mongodb+srv://... (TLS via certifi)
   ▼
MongoDB Atlas    (Cluster0 · AWS ap-south-1 Mumbai · 49,413 Odisha Villages + 2dsphere GIS)
```

---

## Step 1: Deploy Backend API on Render (1-Click Blueprint — 3 Minutes)

Your repository includes [`render.yaml`](../render.yaml) and [`Dockerfile.render`](../Dockerfile.render) (backend-only CPU-PyTorch Docker image with lazy ML/DL loading, `LOW_MEMORY_MODE=true`, `gunicorn --workers 1 --threads 4`, and `/api/health` health check).

1. Click the **1-Click Render Blueprint Deploy** link (or go to **https://dashboard.render.com** → **New +** → **Blueprint** → connect `prakashjenamathematics-prog/krushi-samruddhi-odisha-ai`):
   - **Direct Blueprint Link:** https://render.com/deploy?repo=https://github.com/prakashjenamathematics-prog/krushi-samruddhi-odisha-ai
2. Render automatically reads `render.yaml` (`krushi-samruddhi-odisha-api`, Singapore region, Docker). Enter the prompted secret environment variables:
   - `MONGODB_URI` — copy from your local `PROJECT/backend/.env`
   - `GEMINI_API_KEY` — optional Google Gemini API key *(leave blank if running offline-only)*
   *(Render auto-generates `JWT_SECRET_KEY` and sets `MONGODB_DB_NAME=krushi_samruddhi_odisha`, `SERVE_FRONTEND=false`, `CORS_ORIGINS=*`, and `LOW_MEMORY_MODE=true`.)*
3. Click **Apply** and wait for the Docker build to finish (~4–6 minutes).
4. Copy your live Render URL, e.g. `https://krushi-samruddhi-odisha-api.onrender.com`, and verify:
   - `https://<your-render-service>.onrender.com/api/health`
   - `https://<your-render-service>.onrender.com/api/database-test`

> **Memory Note for Render Free Tier (512 MB RAM):**
> Lazy ML loading + `LOW_MEMORY_MODE=true` keeps startup memory under ~130 MB so the server boots cleanly, serving GIS maps, 49,413 villages, weather, alerts, auth, and SATHI smoothly. Running heavy PyTorch Dual-CNN + Grad-CAM + XGBoost simultaneously can peak near or above 512 MB; if you see memory restarts during Dual-CNN leaf scans on Render Free, upgrade the Render instance to **Starter (2 GB RAM)** or deploy the backend container on **Hugging Face Spaces (16 GB RAM Free)** using the root [`Dockerfile`](../Dockerfile).

---

## Step 2: Deploy Frontend SPA on Vercel (1 Minute)

Your frontend includes [`frontend/vercel.json`](../frontend/vercel.json) with Vite build settings, React Router SPA rewrites (`/(.*) → /index.html`), and asset caching.

1. Go to **https://vercel.com/new** and import **`prakashjenamathematics-prog/krushi-samruddhi-odisha-ai`**.
2. Configure Project Settings:
   - **Framework Preset:** `Vite`
   - **Root Directory:** `frontend` *(click **Edit** and select `frontend`!)*
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Under **Environment Variables**, add:
   - **Name:** `VITE_API_BASE_URL`
   - **Value:** `https://<your-render-service>.onrender.com/api` *(replace with your real Render URL from Step 1, ending with `/api`!)*
4. Click **Deploy** — Vercel builds and publishes your global HTTPS site in ~30 seconds (e.g., `https://krushi-samruddhi-odisha-ai.vercel.app`).

---

## Step 3: Lock Down CORS (Recommended After Vercel Is Live)

Once Vercel gives you your live domain (e.g., `https://krushi-samruddhi-odisha-ai.vercel.app`), optionally tighten `CORS_ORIGINS` in Render → **Environment** from `*` to:
```text
https://krushi-samruddhi-odisha-ai.vercel.app,http://localhost:5173
```

---

## Alternative All-in-One Free 16 GB RAM Backend/Fullstack Host (Hugging Face Spaces)

If you want **16 GB RAM Free** (zero memory limits for simultaneous PyTorch Dual-CNN + Grad-CAM + XGBoost + DQN RL), you can also deploy the root [`Dockerfile`](../Dockerfile) on **Hugging Face Spaces (Docker SDK, CPU basic · 16 GB RAM · Free, Port `7860`)** with secrets `MONGODB_URI`, `MONGODB_DB_NAME=krushi_samruddhi_odisha`, `JWT_SECRET_KEY`, and optional `GEMINI_API_KEY`.

---

## Production Connection Pool Monitoring (MongoDB Atlas)
In MongoDB Atlas → **Metrics**, monitor `Connections` (`connections.current`) and `Opcounters`. Because `backend/database.py` uses a singleton `MongoClient` with `maxPoolSize=20` on 1 Gunicorn worker (`<= 20 connections`), the Render backend stays well below the M0 free-tier 500-connection ceiling.
