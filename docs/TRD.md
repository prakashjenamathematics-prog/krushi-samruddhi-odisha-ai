# Technical Requirements Document (TRD) — Krushi Samruddhi Odisha AI

## 1. Introduction & 2. System Overview
This document specifies the hardware, software, data, spatial, machine-learning, security, and deployment requirements for **Krushi Samruddhi Odisha AI**, a 3-tier bilingual geospatial and multi-model AI platform.

## 3. Hardware Requirements
| Environment | CPU | RAM | Storage | Accelerator |
| :--- | :--- | :--- | :--- | :--- |
| **Development / Training** | 6+ Core x86_64 CPU (Intel Core i5/i7 or AMD Ryzen) | 16 GB RAM | 25 GB SSD free space | NVIDIA RTX 4050 Laptop GPU (or multi-core OneDNN CPU) |
| **Local Demo / Evaluation** | 4+ Core CPU | 8 GB RAM | 10 GB SSD | Optional (CPU inference `< 45 ms`) |
| **Production Server** | 4 vCPU | 8–16 GB RAM | 50 GB NVMe SSD | Optional GPU for batch re-training |

## 4. Software Requirements
- **Operating System:** Windows 10/11 (64-bit) or Ubuntu 22.04+ LTS
- **Python Runtime:** Python 3.11.x (64-bit)
- **Node.js Runtime:** Node.js 20+ / 26.x with `npm`
- **Database Engine:** MySQL Community Server 8.0 (`utf8mb4_unicode_ci`)

## 5–11. Technology Selection & Justification Table

| Layer | Selected Technology | Alternatives Considered | Technical Justification |
| :--- | :--- | :--- | :--- |
| **Frontend UI** | React 19 + Vite 8 + React Router | Next.js, Angular | Preserves existing Vite codebase, sub-2s production builds, clean SPA state sharing across GIS & SATHI. |
| **Localization** | `i18next` + `react-i18next` + `Noto Sans Oriya` | Custom Context Dict | Industry-standard key parity, instant runtime language switching (`or`/`en`), crisp Odia Unicode ligature rendering. |
| **Data Visualization** | Recharts + React-Leaflet 5 (Leaflet 1.9) | Mapbox GL, D3.js | Zero proprietary map API keys required; native `EPSG:4326` GeoJSON rendering and responsive SVG charts. |
| **Backend API** | Python Flask 3.1 + SQLAlchemy 2 + PyMySQL | FastAPI, Django | Preserves existing Flask blueprint architecture while natively hosting Scikit-learn, XGBoost, Stable-Baselines3, and PyTorch in-process. |
| **Relational DB** | MySQL 8.0 (`InnoDB`, `utf8mb4`) | PostgreSQL, SQLite | Preserves existing MySQL design, supports strict FK constraints across 49,413 villages and native Odia UTF-8 storage. |
| **GIS Engine** | GeoPandas + Pyogrio + Shapely 2 + PyProj + PyShp | GDAL CLI | Vectorized C++ shapefile reading, `make_valid` polygon repair, exact `LCC_WGS84 → EPSG:4326` reprojection, and O(1) LGD indexing. |
| **Crop-Yield ML** | XGBoost 3.2 + Scikit-learn 1.9 | Neural Tabular, SVR | Superior handling of mixed categorical/meteorological tabular features plus native `reg:quantileerror` 80% uncertainty intervals. |
| **Decision RL** | Gymnasium 1.4 + Stable-Baselines3 2.9 (`DQN`, `PPO`, `A2C`) | Custom Q-table | Continuous 9-dimensional agro-environmental state space cannot be discretized without curse of dimensionality; SB3 enables rigorous multi-seed benchmarking. |
| **Plant Disease DL** | PyTorch 2.x + `timm` (`EfficientNet-B0`, `MobileNetV3-Large`) | Custom scratch CNN | Pretrained ImageNet representations achieve >83% 50-class accuracy with compact checkpoints (`15.8 MB` / `16.4 MB`) and native gradient hooks for Grad-CAM. |
| **Report Exports** | Python `csv` + `openpyxl` + `reportlab` | Client-only print | Generates server-verified UTF-8 BOM CSV, native Excel `.xlsx`, and formatted landscape `.pdf` directly from MySQL queries. |

## 12. REST API Specifications
All endpoints communicate over JSON (`Content-Type: application/json`, `ensure_ascii = False` for Odia Unicode) except `POST /api/predict/disease` (`multipart/form-data`) and `GET /api/reports/export` (binary file stream).

## 13. External Integrations
1. **Open-Meteo Forecast API (`api.open-meteo.com/v1/forecast`):** Live current weather, past 7 days, and 7-day daily agro-weather forecast at village `latitude, longitude`.
2. **NASA POWER Agroclimatology API (`power.larc.nasa.gov`):** Historical MERRA-2 monthly temperature and precipitation (`1997–2015`) for Odisha's 30 district centroids.

## 14. Development & 15. Deployment Environment
- Local development uses `PROJECT/backend/venv` (Python 3.11) on `127.0.0.1:5000` and Vite dev/preview server on `localhost:5173`.
- Production deployment uses Gunicorn/Waitress behind Nginx TLS termination, static CDN/Nginx hosting for `frontend/dist`, and managed MySQL 8.0 with daily `mysqldump` backups.

## 16. Security, 17. Performance, 18. Scalability, 19. Compatibility & 20. Constraints
- **Security:** `bcrypt` 12-round password hashing, `HS256` JWT tokens, RBAC decorators, sliding-window rate limiting, Pillow image verification, and `X-Content-Type-Options: nosniff`.
- **Performance:** District GeoJSON pre-dissolved and topology-simplified; village LGD lookup indexed in `village_lgd_index.json` (`O(1)` disk seek).
- **Scalability:** Stateless JWT API tier allows horizontal worker scaling; database schema supports adding a `state_id` parent table for multi-state expansion.
- **Compatibility:** Tested on modern Chromium/Edge/Firefox desktop and mobile viewports (`320px` to `1920px`).
