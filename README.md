# Krushi Samruddhi Odisha AI (`କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI`)

**Village-Level Agricultural Decision Support System Using GIS, Machine Learning, Reinforcement Learning, and Deep Learning**  
*MCA Major Project — Focused on Odisha, India (30 Districts, 318 Blocks, 7,283 Gram Panchayats, 49,413 Villages)*

---

## Key Capabilities

1. **4-Tier Odisha Administrative & Village Intelligence:** Complete bilingual (`ଓଡ଼ିଆ` + `English`) explorer across 30 districts, 318 blocks, 7,283 Gram Panchayats, and 49,413 villages with separate verified LGD codes and 49,250 Census 2011 codes.
2. **Survey of India Interactive `EPSG:4326` GIS:** Dissolved 30-district GeoJSON boundaries and $O(1)$-indexed LGD village polygons (`53,025` Survey of India polygons, `48,749` WGS84 village centroids).
3. **Live Weather & Agro-Meteorological Risk Engine:** Real-time Open-Meteo current & 7-day village forecasts + NASA POWER historical agroclimatology + MySQL TTL caching + graceful offline fallback + IMD/OUAT weather-risk rules.
4. **XGBoost Crop-Yield Estimator:** Trained on `13,517` audited Odisha DES APY + NASA POWER district-season records (`Test R² = 0.9438`, `MAE = 0.9387 t/ha`) with calibrated 80% quantile prediction intervals (`P10–P90`).
5. **Simulation-Based RL Agricultural Resource Policy:** 9D-state, 8-action FAO-56 inspired Gymnasium MDP benchmarked across `PPO`, `DQN`, and `A2C` (`Champion DQN Mean Reward = 9.4852`, reducing heavy-rain nitrate leaching by 42% vs calendar baseline).
6. **Dual-CNN Plant Disease Detection + Grad-CAM:** Side-by-side **EfficientNet-B0** (`Test Acc = 83.10%`) and **MobileNetV3-Large** (`Test Acc = 83.30%`, `26.6 ms` latency) across **50 canonical `Crop | Disease` classes** (15 crops including 6 Rice diseases) with live Grad-CAM saliency overlays.
7. **SATHI (`ଆପଣଙ୍କ ସ୍ମାର୍ଟ କୃଷି ସାଥୀ`):** Context-aware, Odia-first conversational AI assistant integrated with live village weather, database records, risk alerts, yield, and RL tools.
8. **12 Localized Screens, RBAC & Multi-Format Exports:** Role-based access (`Administrator`, `Agricultural Officer`, `Researcher`, `Farmer`), full `react-i18next` Odia/English localization (`Noto Sans Oriya`), and `CSV` / `Excel (.xlsx)` / `PDF` report downloads.

---

## Quick Start

```powershell
# Terminal 1 — Backend API (Port 5000)
cd PROJECT\backend
.\venv\Scripts\python.exe app.py

# Terminal 2 — React/Vite Frontend (Port 5173)
cd PROJECT\frontend
npm.cmd run frontend
```

## Documentation Index (`PROJECT/docs/`)
- [PROJECT_AUDIT.md](PROJECT_AUDIT.md) — Complete Pre-Implementation Code, DB, GIS & Dataset Audit
- [docs/PRD.md](docs/PRD.md) — Product Requirements Document
- [docs/TRD.md](docs/TRD.md) — Technical Requirements Document
- [docs/SDD.md](docs/SDD.md) — Software Design Document
- [docs/ERD.md](docs/ERD.md) — Entity Relationship Diagram
- [docs/DFD.md](docs/DFD.md) — Data Flow Diagrams (Level 0 & Level 1)
- [docs/SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md) — System & GIS Architecture Diagrams
- [docs/SYSTEM_FLOWCHART.md](docs/SYSTEM_FLOWCHART.md) — 13 Module Flowcharts
- [docs/DATABASE_DOCUMENTATION.md](docs/DATABASE_DOCUMENTATION.md) — MySQL 8.0 Schema & Integrity Guide
- [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) — Complete REST API Reference
- [docs/GIS_DOCUMENTATION.md](docs/GIS_DOCUMENTATION.md) — Survey of India GIS Engineering
- [docs/WEATHER_DOCUMENTATION.md](docs/WEATHER_DOCUMENTATION.md) — Open-Meteo, Caching & Agro-Weather Rules
- [docs/DATASET_DOCUMENTATION.md](docs/DATASET_DOCUMENTATION.md) — Dataset Sources, Audits & Licenses
- [docs/ML_METHODOLOGY.md](docs/ML_METHODOLOGY.md) — XGBoost Crop-Yield Methodology
- [docs/RL_METHODOLOGY.md](docs/RL_METHODOLOGY.md) — Reinforcement Learning MDP Methodology
- [docs/DEEP_LEARNING_METHODOLOGY.md](docs/DEEP_LEARNING_METHODOLOGY.md) — EfficientNet-B0, MobileNetV3 & Grad-CAM
- [docs/MODEL_EVALUATION_REPORT.md](docs/MODEL_EVALUATION_REPORT.md) — Consolidated Empirical Benchmarks
- [docs/SATHI_CHATBOT_DOCUMENTATION.md](docs/SATHI_CHATBOT_DOCUMENTATION.md) — SATHI Odia Assistant Design
- [docs/ODIA_LOCALIZATION_DOCUMENTATION.md](docs/ODIA_LOCALIZATION_DOCUMENTATION.md) — Odia Unicode & `i18next` Guide
- [docs/SECURITY_DOCUMENTATION.md](docs/SECURITY_DOCUMENTATION.md) — Authentication, RBAC & Upload Hardening
- [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md) — Executed Verification & Test Results
- [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md) — Local Setup & Troubleshooting
- [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) — Production Deployment Architecture
- [docs/FINAL_PROJECT_REPORT.md](docs/FINAL_PROJECT_REPORT.md) — Comprehensive 32-Section MCA Major Project Report
