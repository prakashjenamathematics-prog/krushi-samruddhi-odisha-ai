# Krushi Samruddhi Odisha AI — Technical & Academic Documentation Index

This directory contains the complete software engineering, database, GIS, machine learning, reinforcement learning, deep learning, Odia localization, security, and MCA major project documentation suite for **Krushi Samruddhi Odisha AI** (*Village-Level Agricultural Decision Support System Using GIS, Machine Learning, Reinforcement Learning and Deep Learning*).

## 1. Project Audit, Requirements & System Design
- [PROJECT_AUDIT.md](./PROJECT_AUDIT.md) — Pre-implementation codebase, database, GIS, dataset, and security audit
- [PRD.md](./PRD.md) — Product Requirements Document (FR-01 through FR-16, personas, journeys, acceptance criteria)
- [TRD.md](./TRD.md) — Technical Requirements Document (stack, runtime SLAs, hardware/software specifications)
- [SDD.md](./SDD.md) — Software Design Document (modular subsystem architecture, React component hierarchy, Flask services)
- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) — 5-tier architectural diagrams and subsystem interactions
- [SYSTEM_FLOWCHART.md](./SYSTEM_FLOWCHART.md) — End-to-end operational flowcharts (Auth, GIS, Weather, Yield, RL, DL Grad-CAM, SATHI)
- [DFD.md](./DFD.md) — Level 0, Level 1, and Level 2 Data Flow Diagrams
- [ERD.md](./ERD.md) — Entity-Relationship Diagram for the 17-table `utf8mb4` MySQL 8.0 schema

## 2. Data, Database, GIS & Agro-Weather Engineering
- [DATABASE_DOCUMENTATION.md](./DATABASE_DOCUMENTATION.md) — Normalized MySQL 8.0 schema, foreign keys, indexes, and 49,413-village census/LGD seed pipeline
- [GIS_DOCUMENTATION.md](./GIS_DOCUMENTATION.md) — Survey of India `EPSG:4326` shapefile validation (`53,025` polygons), district dissolution, and O(1) LGD village boundary indexing
- [WEATHER_DOCUMENTATION.md](./WEATHER_DOCUMENTATION.md) — Open-Meteo live/7-day forecast integration, MySQL TTL cache, offline fallback, and IMD/OUAT agro-risk thresholds
- [DATASET_DOCUMENTATION.md](./DATASET_DOCUMENTATION.md) — Provenance, licensing, cleaning, and split integrity for administrative, GIS, DES APY, NASA POWER MERRA-2, and 50-class plant disease datasets
- [API_DOCUMENTATION.md](./API_DOCUMENTATION.md) — Complete REST API reference across all 12 Flask blueprints

## 3. AI, Machine Learning, Reinforcement Learning & Deep Learning
- [ML_METHODOLOGY.md](./ML_METHODOLOGY.md) — Odisha Crop-Yield Estimation (`XGBoost` + `q10`/`q90` quantile intervals vs Mean, Ridge, and Random Forest baselines)
- [RL_METHODOLOGY.md](./RL_METHODOLOGY.md) — Simulation-based FAO-56 Gymnasium MDP and multi-seed `PPO`, `DQN`, and `A2C` evaluation
- [DEEP_LEARNING_METHODOLOGY.md](./DEEP_LEARNING_METHODOLOGY.md) — Two-stage transfer learning for `EfficientNet-B0` and `MobileNetV3-Large` across 50 `Crop | Disease` classes with live Grad-CAM saliency
- [MODEL_EVALUATION_REPORT.md](./MODEL_EVALUATION_REPORT.md) — Consolidated empirical held-out test metrics across all four AI subsystems
- [SATHI_CHATBOT_DOCUMENTATION.md](./SATHI_CHATBOT_DOCUMENTATION.md) — SATHI (`ଆପଣଙ୍କ ସ୍ମାର୍ଟ କୃଷି ସାଥୀ`) bilingual Odia/English tool-routing conversational engine

## 4. Localization, Security, Testing & Operations
- [ODIA_LOCALIZATION_DOCUMENTATION.md](./ODIA_LOCALIZATION_DOCUMENTATION.md) — `react-i18next` EN/OR parity, `Noto Sans Oriya` typography, and `utf8mb4` database storage
- [SECURITY_DOCUMENTATION.md](./SECURITY_DOCUMENTATION.md) — JWT RBAC, password hashing, upload validation, rate limiting, SQL parameterization, and audit trails
- [TESTING_REPORT.md](./TESTING_REPORT.md) — Automated `pytest` end-to-end verification suite and frontend build/lint checks
- [INSTALLATION_GUIDE.md](./INSTALLATION_GUIDE.md) — Local developer installation and setup walkthrough
- [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md) — Production WSGI/Nginx/MySQL deployment guidelines
- [FINAL_PROJECT_REPORT.md](./FINAL_PROJECT_REPORT.md) — Comprehensive MCA Major Project academic thesis report with IEEE literature references
