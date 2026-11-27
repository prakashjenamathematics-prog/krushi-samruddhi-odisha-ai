# Product Requirements Document (PRD) — Krushi Samruddhi Odisha AI

## 1. Introduction
**Krushi Samruddhi Odisha AI** is a bilingual (Odia & English), village-level agricultural decision-support system engineered for Odisha, India. It unifies official administrative master data, Survey of India geospatial boundaries, live and historical meteorological data, agro-risk advisories, statistical crop-yield estimation, reinforcement-learning resource policies, deep-learning leaf-disease diagnostics, and **SATHI**, an Odia-first conversational AI assistant.

## 2. Product Overview
- **Product Name:** Krushi Samruddhi Odisha AI (`କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI`)
- **Domain:** Agricultural Informatics, Geospatial Intelligence & Applied AI
- **Coverage:** 30 Districts, 318 Blocks, 7,283 Gram Panchayats, and 49,413 Villages across Odisha.

## 3. Background
Smallholder agriculture in Odisha faces high monsoon variability, unseasonal dry spells, coastal cyclonic rainfall, soil nutrient leaching, and foliar crop diseases (such as Rice Blast, Brown Spot, Sheath Blight, and Tungro). Existing portals present fragmented district-level PDFs or English-only interfaces disconnected from village-level GIS and localized AI decision tools.

## 4. Problem Statement
Farmers, Block Agricultural Officers, and researchers lack a single Odia-accessible platform that links exact LGD/Census-verified village coordinates with live meteorological observations, historical crop performance, resource-efficient irrigation/fertilizer recommendations, and rapid multi-model leaf-disease screening.

## 5. Existing System Limitations
1. Disconnected silos for administrative directories (LGD/Census), GIS shapefiles, weather portals, and crop statistics.
2. English-dominant interfaces inaccessible to Odia-speaking rural communities.
3. Absence of uncertainty bounds on yield estimates or transparent limitations on AI diagnostics.

## 6. Proposed System
A modular full-stack web platform (React 19 + Flask + MySQL 8.0) integrating:
- Relational 4-tier Odisha administrative hierarchy (`District → Block → GP → Village`).
- Survey of India `EPSG:4326` District and LGD-matched Village boundary GIS layers.
- Live Open-Meteo current/7-day forecast weather + NASA POWER agroclimatology + MySQL caching & fallback.
- Scientifically evaluated **XGBoost** crop-yield estimator with 80% quantile prediction intervals.
- **Simulation-Based Reinforcement Learning** (`DQN` / `PPO` / `A2C`) crop-water-nutrient policy engine.
- Dual-CNN (**EfficientNet-B0** & **MobileNetV3-Large**) 50-class plant leaf disease classifier with **Grad-CAM** visual explanations.
- **SATHI**, a context-aware Odia-first conversational agricultural assistant.

## 7. Product Vision
Empower Odisha's agricultural stakeholders with transparent, localized, evidence-based intelligence at the individual village level while maintaining an extensible architecture adaptable to additional Indian states.

## 8. Product Objectives
- **OBJ-01:** Centralize Odisha agricultural, geospatial, and meteorological intelligence.
- **OBJ-02:** Connect 30 districts, 318 blocks, 7,283 GPs, and 49,413 villages with separate LGD and Census 2011 identifiers.
- **OBJ-03:** Deliver interactive `EPSG:4326` GIS boundary visualization without fabricating missing polygons.
- **OBJ-04 & OBJ-05:** Provide village-specific weather intelligence and rule-validated agricultural risk alerts.
- **OBJ-06 – OBJ-09:** Train, benchmark, and serve XGBoost, RL (`DQN`/`PPO`/`A2C`), EfficientNet-B0, and MobileNetV3-Large models.
- **OBJ-10 – OBJ-12:** Deliver multi-format analytics exports (`CSV`, `XLSX`, `PDF`), RBAC security, Odia localization, and academic documentation.

## 9. Scope
All 12 functional screens, bilingual `or`/`en` localization, SATHI assistant, REST APIs, MySQL 8.0 relational schema, GIS spatial indexing, AI training/evaluation pipelines, and automated verification.

## 10. Out-of-Scope Items
- Automated IoT solenoid valve actuation in physical farm fields.
- Automated chemical pesticide prescription without human agricultural officer review.
- Paid commercial satellite tasking or paid SMS gateway dispatch.

## 11. Target Users & 12. User Roles
1. **Farmer (`କୃଷକ`):** Checks village weather, risk alerts, crop yield estimates, leaf disease screening, and asks SATHI in Odia.
2. **Agricultural Officer (`କୃଷି ଅଧିକାରୀ`):** Manages master village records, publishes verified risk advisories, and monitors block/district conditions.
3. **Researcher (`ଗବେଷକ`):** Evaluates XGBoost, RL, and CNN benchmarks, inspects historical agroclimatology, and exports datasets/reports.
4. **Administrator (`ପ୍ରଶାସକ`):** Manages users, roles, master data integrity, AI model registry, system health, and security audit logs.

## 13. User Personas
- **Bidyadhar Behera (Farmer, Khordha):** Prefers Odia (`ଓଡ଼ିଆ`), cultivates 2 ha Kharif paddy and Rabi green gram, needs timely rain/irrigation guidance and quick leaf symptom checks.
- **Smt. Priyanka Panda (Block Agricultural Officer):** Needs verified village LGD lookup, weather-risk scanning, and district advisory publishing.
- **Prof. Debashish Sahoo (Agricultural AI Researcher):** Requires leakage-free test metrics (`MAE`, `RMSE`, `R²`, `Macro F1`, multi-seed RL rewards) and Excel/CSV exports.

## 14. User Journeys
1. **Farmer Journey:** Login → Switch/keep Odia → Select District/Block/GP/Village → View 7-day forecast → Ask SATHI *"କେବେ ପାଣି ଦେବି?"* → Upload paddy leaf photo for dual-CNN + Grad-CAM check.
2. **Officer Journey:** Login → Risk Alerts → Scan Village Weather Risks → Publish Officer-Verified Advisory → Export PDF report.
3. **Admin Journey:** Login → Administration → Inspect AI Model Registry & MySQL/GIS Status → Create Officer user → Audit security logs.

## 15. Functional Requirements (FR-01 to FR-16)
- **FR-01 Authentication:** Secure bcrypt/werkzeug password hashing, JWT bearer sessions, login/logout, password change, reset request logging.
- **FR-02 Role-Based Authorization:** Strict route and API guards across Administrator, Agricultural Officer, Researcher, and Farmer; self-role escalation blocked (`HTTP 403`).
- **FR-03 Dashboard:** Real-time MySQL KPIs, Odisha district GeoJSON map preview, seasonal rainfall/crop charts, active alerts, recent logs, and AI model status.
- **FR-04 Administrative Data Management:** Hierarchical CRUD, search, filtering, pagination, and referential integrity across Districts, Blocks, GPs, and Villages.
- **FR-05 Village Explorer:** Bilingual village directory with detail view uniting hierarchy, LGD, Census 2011 code, WGS84 coordinates, weather, alerts, and crop yields.
- **FR-06 GIS Visualization:** Interactive Leaflet `EPSG:4326` map with 30 Survey of India dissolved districts and O(1)-indexed LGD village polygons.
- **FR-07 Weather Information:** Live Open-Meteo current + 7-day forecast + historical trends + MySQL TTL cache + graceful offline fallback + data-type badges.
- **FR-08 Agricultural Risk Alerts:** Active/resolved lifecycle, severity (`Low`/`Medium`/`High`), officer-verified vs weather-rule labeling.
- **FR-09 Crop-Yield Estimation:** XGBoost regression + 80% quantile prediction interval trained on Odisha DES APY + NASA POWER agroclimatology.
- **FR-10 RL Agricultural Recommendations:** Stable-Baselines3 policy trained on a documented 9-state, 8-action Gymnasium agro-management MDP.
- **FR-11 Plant-Disease Detection:** Dual EfficientNet-B0 and MobileNetV3-Large inference across 50 canonical classes with Grad-CAM saliency and non-prescriptive safety guidance.
- **FR-12 Reports & Analytics:** District coverage, crop-yield trends, risk breakdowns, and `CSV` / `XLSX` / `PDF` downloads.
- **FR-13 User Profile:** Bilingual profile editing, language persistence, notification toggle, password update, and locked role field.
- **FR-14 Administration:** User CRUD, activation/deactivation, role matrix, AI model registry, and system status.
- **FR-15 Audit Logs:** Persistent `user_activity_logs` tracking logins, administrative edits, AI inferences, and exports.
- **FR-16 Data Export & Odia Localization:** UTF-8 BOM CSV, OOXML Excel, PDF reports, and complete `react-i18next` Odia (`or`) + English (`en`) UI localization.

## 16. Non-Functional Requirements
- **Performance:** O(1) indexed GIS village lookup (`< 15 ms`); cached weather retrieval (`< 20 ms`); CPU CNN inference (`< 50 ms`).
- **Security:** Parameterized SQL queries, bcrypt hashing, JWT expiry, MIME + Pillow image verification, rate limiting, and sanitized HTTP 500 responses.
- **Reliability & Availability:** Automatic MySQL weather-cache fallback when external APIs are unreachable.
- **Usability & Accessibility:** WCAG AA high-contrast palette, `Noto Sans Oriya` typography, 42px+ touch controls, show/hide password toggles, responsive layouts.
- **Data Integrity:** Foreign-key constraints (`ON DELETE RESTRICT` on master hierarchy), unique LGD constraints, separate Census 2011 vs LGD columns.

## 17. Business Rules
1. Never fabricate dashboard statistics, GIS village polygons, weather readings, or official government disaster warnings.
2. Keep LGD codes and Census 2011 codes strictly separate.
3. Label RL recommendations as `SIMULATION-BASED RL MODEL` and CNN outputs as `AI-GENERATED PRELIMINARY SCREENING`.
4. Users cannot alter their own administrative role.

## 18. System Constraints & 19. Assumptions
- Local MySQL 8.0 (`utf8mb4`) is required for bilingual relational storage.
- 664 of 49,413 Odisha villages lack a polygon match in Survey of India `ODISHA.shp`; the system transparently reports missing coordinates/polygons rather than inventing locations.

## 20. Dependencies
- Open-Meteo Meteorological API (free non-commercial forecast/current endpoint).
- Survey of India `ODISHA.shp` shapefile and audited PlantVillage / PlantDoc / RiceLeafDiseaseBD split manifests.

## 21. Acceptance Criteria & 22. Success Criteria
All 12 screens render in Odia and English, Vite builds with 0 errors, MySQL stores 49,413 villages with referential integrity, all 4 AI models are trained and evaluated on held-out splits, SATHI executes real backend tools, and automated `pytest` tests pass.

## 23. Risks & Mitigations
- **External Weather Outage:** Mitigated via MySQL `weather_data` payload caching with `CACHED` badge.
- **Field Image Domain Shift:** Mitigated via dual-model agreement check, confidence warnings (`< 60%`), Grad-CAM inspection, and mandatory KVK/Officer consultation guidance.

## 24. Future Enhancements
- State-code partitioning to onboard neighbouring states (Chhattisgarh, West Bengal, Andhra Pradesh).
- Odia speech-to-text (ASR) and text-to-speech (TTS) voice interface for SATHI.
- Multi-season wet-field agronomic trials with OUAT Krushi Vigyan Kendras to calibrate RL transition dynamics on IoT soil-moisture sensors.
