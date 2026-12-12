---
title: Krushi Samruddhi Odisha AI
emoji: 🌾
colorFrom: green
colorTo: red
sdk: docker
app_port: 7860
short_description: Village-level Odia/English Smart Agriculture GIS, ML, RL & DL Platform powered by MongoDB Atlas
---

# Krushi Samruddhi Odisha AI (`କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI`)

**Village-Level Bilingual Agricultural Decision Support System Using MongoDB Atlas, Survey of India GIS, Quantile XGBoost, Simulation-Based RL, and Consensus Dual-CNN Leaf Screening**

> **Live Web App (Vercel):** https://krushi-samruddhi-odisha-ai.vercel.app  
> **Live Backend API (Render + MongoDB Atlas):** https://krushi-samruddhi-odisha-api.onrender.com/api/health  
> **MCA Major Project** — Department of Master of Computer Applications, School of Information Science, Presidency University, Bengaluru  
> **Author:** Prakash Jena (`20252MCA0019`) | **Project Guide:** Mr. Suhel Khan (Assistant Professor)  
> **Coverage:** All **30 Districts**, **318 Blocks**, **7,283 Gram Panchayats**, and **49,413 Villages** of Odisha, India

---

## Key Capabilities & Verified Benchmarks

1. **Cloud-Native MongoDB Atlas Persistence (`MongoDB 8.0` on `AWS ap-south-1` Mumbai):**
   - Migrated all **18 normalized domain collections (`64,579+` documents)** plus atomic sequence `counters` into MongoDB Atlas (`krushi_samruddhi_odisha`, ~26 MB compressed storage, **71 production indexes**).
   - Uses the **Extended Reference Pattern** (eliminating 4-way relational joins on village/block/GP/district queries) and a native **`2dsphere` GeoJSON index** across **48,749 WGS84 georeferenced Odisha villages** for instant `$geoNear` GPS snapping.
2. **4-Tier Bilingual Administrative Explorer (`ଓଡ଼ିଆ` + `English`):**
   - Complete drilldown across **30 Districts**, **318 Blocks**, **7,283 Gram Panchayats**, and **49,413 Villages** with verified LGD codes and **49,250 Census 2011 codes** (`100%` Odia/English `react-i18next` key parity).
3. **Survey of India Interactive `EPSG:4326` GIS:**
   - Dissolved 30-district GeoJSON boundaries + O(1) LGD-indexed village polygons (**53,025 Survey of India polygons**), vectorized `pyproj` reprojection, and Shapely geometry validation.
4. **Live Weather & Agro-Meteorological Risk Engine:**
   - Real-time Open-Meteo current & 7-day village forecasts (including `0 cm` soil temperature and topsoil moisture), MongoDB Atlas 60-minute TTL caching, ISRIC SoilGrids v2 spatial topsoil lookup, and IMD/OUAT weather-risk advisory rules.
5. **Chronological Quantile Crop-Yield Forecasting (`XGBoost`):**
   - Trained on **13,517 audited Odisha DES APY (1997–2015) + NASA POWER** rows under strict temporal validation (Train `<=2011`, Val `2012–2013`, Test `2014–2015`):
   - **Test `R² = 0.9438`**, **Test `MAE = 0.9387 t/ha`**, **Rice `MAE = 0.6132 t/ha`**, CPU latency `0.044 ms`/sample, with calibrated `P10–P90` quantile harvest ranges.
6. **Simulation-Based RL Resource Scheduling (`DQN`, `PPO`, `A2C`):**
   - 9-state, 8-action FAO-56 crop-water-nutrient Gymnasium simulator evaluated over **240 unseen episodes** (`3 seeds × 80`).
   - **Champion DQN** achieves mean reward **`9.50`** vs **`1.65`** Fixed Calendar (Welch's `t = 11.84`, `p = 1.66 × 10⁻²⁸`), yield index `0.890`, and a **`38.5%` reduction in simulated nitrate leaching** (labeled transparently as `SIMULATION-BASED RL MODEL`).
7. **OOD-Gated Consensus Dual-CNN Leaf Pathology + Grad-CAM:**
   - Parallel **EfficientNet-B0** (`83.10%` Top-1, `40.8 ms` CPU) and **MobileNetV3-Large** (`83.30%` Top-1, `26.6 ms` CPU) across **50 canonical `Crop | Disease` classes** (15 crops including 6 Odisha Rice diseases).
   - **Soft-Voting Ensemble:** `86.12%` Top-1 (`+2.82 pp`), `96.38%` Top-3.
   - **Consensus Reliability Gate:** `92.67%` accuracy when both CNNs agree (`82.3%` of leaves) vs `55.68%` on disagreements (`+37.0 pp` separation), paired with spatial **Grad-CAM** overlays and an offline **Stage 0 foliar OOD filter** (`100.0%` real-leaf recall).
8. **SATHI (`ଆପଣଙ୍କ ସ୍ମାର୍ଟ କୃଷି ସାଥୀ`) Bilingual Assistant & Governance:**
   - Context-aware Odia/English chat grounded in live weather, village GIS, SoilGrids, risk alerts, yield, and RL tools (with optional Gemini Flash synthesis and offline fallback).
   - 4-role RBAC (`Administrator`, `Agricultural Officer`, `Researcher`, `Farmer`), PBKDF2-SHA256 + HS256 JWT auth, activity audit logs, farmer inquiry management, and `CSV` / `Excel (.xlsx)` / `PDF` report exports.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, Vite 8, Leaflet (`EPSG:4326`), Recharts, `react-i18next` (`Noto Sans Oriya`), Axios |
| **Backend API** | Python 3.11, Flask (14 Blueprints), Gunicorn, PBKDF2-SHA256 + HS256 JWT RBAC, ReportLab / OpenPyXL |
| **Database** | **MongoDB Atlas (`MongoDB 8.0`)**, `pymongo`, `dnspython`, `certifi`, Extended Reference Schema, `2dsphere` GIS Index |
| **AI / ML / RL / DL** | XGBoost + Quantile Regression, Stable-Baselines3 (`DQN`/`PPO`/`A2C`) + Gymnasium, PyTorch + `timm` (EfficientNet-B0 & MobileNetV3-Large) + Grad-CAM |
| **Geospatial & Live Data** | Survey of India `ODISHA.shp` (`pyshp`, `pyproj`, `shapely`), Open-Meteo Forecast API, ISRIC SoilGrids v2.0, Optional Google Gemini API |
| **Container & Cloud** | Multi-stage `Dockerfile` (Node 20 + Python 3.11, Port `7860`) ready for **Hugging Face Spaces (16 GB RAM Free)** |

---

## Local Setup & Quick Start

### 1. Configure Environment Variables
Copy `backend/.env.example` to `backend/.env` and provide your **MongoDB Atlas** connection string (never commit `.env`):

```env
MONGODB_URI=mongodb+srv://<db_user>:<db_password>@<cluster>.mongodb.net/?retryWrites=true&w=majority&appName=KrushiSamruddhiOdisha
MONGODB_DB_NAME=krushi_samruddhi_odisha
JWT_SECRET_KEY=replace-with-a-long-random-secret
GEMINI_API_KEY=optional-google-gemini-api-key
```

### 2. Install & Run Backend + Frontend

```powershell
# Backend Setup & API (Port 5000)
cd PROJECT\backend
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt
.\venv\Scripts\python.exe app.py

# Terminal 2 — React / Vite Frontend (Port 5173)
cd PROJECT\frontend
npm.cmd install
npm.cmd run dev
```

*(If migrating an existing local MySQL 8.0 dump into MongoDB Atlas, run `.\backend\venv\Scripts\python.exe database\migrate_mysql_to_mongodb.py` from `PROJECT/`.)*

### 3. Run Automated End-to-End Verification (`11/11` Passing on Atlas)

```powershell
cd PROJECT
.\backend\venv\Scripts\python.exe -m pytest -v backend\tests\test_complete_system.py
```

Verified live against MongoDB Atlas `Cluster0`:
- `11/11` tests passing (health, Atlas ping, 49,413-village & GIS integrity, JWT/RBAC, 409 FK protection, Survey of India boundary polygons, live weather + Atlas cache, XGBoost + DQN RL, Dual-CNN + Grad-CAM, Odia/English SATHI tools, CSV/XLSX/PDF exports, and 100% Odia/English i18n parity).
- Native `$geoNear` `2dsphere` nearest-village query and farmer inquiry CRUD verified live on Atlas.

---

## Free 24×7 Cloud Deployment (Vercel Frontend + Render Backend + MongoDB Atlas)

The repository is pre-configured for a split production deployment across **Vercel** (React 19 + Vite 8 SPA) and **Render** (Flask + PyMongo + AI Docker API) connected to **MongoDB Atlas (`AWS Mumbai`)**:

1. **Backend on Render (1-Click Blueprint via [`render.yaml`](render.yaml) & [`Dockerfile.render`](Dockerfile.render)):**
   - Open https://render.com/deploy?repo=https://github.com/prakashjenamathematics-prog/krushi-samruddhi-odisha-ai
   - Provide `MONGODB_URI` (and optional `GEMINI_API_KEY`) when prompted (`JWT_SECRET_KEY`, `CORS_ORIGINS=*`, `LOW_MEMORY_MODE=true`, and `/api/health` are pre-configured).
   - *(Note: Lazy ML loading keeps Render boot RAM lean; for heavy concurrent PyTorch Dual-CNN + Grad-CAM scans without 512 MB free-tier limits, use Render Starter 2 GB or the included 16 GB Free [`Dockerfile`](Dockerfile) on Hugging Face Spaces.)*
2. **Frontend on Vercel ([`frontend/vercel.json`](frontend/vercel.json)):**
   - Import this GitHub repo in **Vercel** with **Root Directory = `frontend`** and **Framework = `Vite`**.
   - Add environment variable: `VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api`.
   - Click **Deploy**.

See [`docs/FREE_CLOUD_DEPLOYMENT_STEPS.md`](docs/FREE_CLOUD_DEPLOYMENT_STEPS.md) for the complete step-by-step guide and MongoDB Atlas monitoring notes.

---

## Research Deliverables & Documentation Index (`docs/`)

- [`docs/FREE_CLOUD_DEPLOYMENT_STEPS.md`](docs/FREE_CLOUD_DEPLOYMENT_STEPS.md) — MongoDB Atlas + Hugging Face Spaces Deployment Guide
- [`docs/Krushi_Samruddhi_Odisha_AI_Project_Report.pdf`](docs/Krushi_Samruddhi_Odisha_AI_Project_Report.pdf) — Complete MCA Major Project Report (`.pdf` & `.docx`)
- [`docs/Krushi_Samruddhi_Odisha_AI_Final_Review_PPT.pptx`](docs/Krushi_Samruddhi_Odisha_AI_Final_Review_PPT.pptx) — 6-Slide Final Review Presentation (`.pptx` & `.pdf`)
- [`docs/Krushi_Samruddhi_Odisha_AI_IEEE_Paper_Overleaf.zip`](docs/Krushi_Samruddhi_Odisha_AI_IEEE_Paper_Overleaf.zip) — 6-Page Overleaf-Ready IEEE Conference Paper & Figures
- [`ml/Krushi_Samruddhi_Odisha_AI_Research_Experiments.ipynb`](ml/Krushi_Samruddhi_Odisha_AI_Research_Experiments.ipynb) — Reproducible Unified Research Experiments Notebook
- [`docs/PRD.md`](docs/PRD.md) | [`docs/TRD.md`](docs/TRD.md) | [`docs/SDD.md`](docs/SDD.md) | [`docs/SYSTEM_ARCHITECTURE.md`](docs/SYSTEM_ARCHITECTURE.md)
- [`docs/API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md) | [`docs/GIS_DOCUMENTATION.md`](docs/GIS_DOCUMENTATION.md) | [`docs/SECURITY_DOCUMENTATION.md`](docs/SECURITY_DOCUMENTATION.md)
- [`docs/ML_METHODOLOGY.md`](docs/ML_METHODOLOGY.md) | [`docs/RL_METHODOLOGY.md`](docs/RL_METHODOLOGY.md) | [`docs/DEEP_LEARNING_METHODOLOGY.md`](docs/DEEP_LEARNING_METHODOLOGY.md) | [`docs/MODEL_EVALUATION_REPORT.md`](docs/MODEL_EVALUATION_REPORT.md)
