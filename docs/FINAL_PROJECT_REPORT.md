# FINAL MCA MAJOR PROJECT REPORT

---

## 1. Title Page

**PROJECT TITLE:**  
# KRUSHI SAMRUDDHI ODISHA AI  
### *Village-Level Agricultural Decision Support System Using GIS, Machine Learning, Reinforcement Learning and Deep Learning*

**Academic Program:** Master of Computer Applications (MCA) — Major Project  
**Geographic Focus:** State of Odisha, India (30 Districts • 318 Blocks • 7,283 Gram Panchayats • 49,413 Villages)  
**Academic Year:** 2026

---

## 2. Certificate (Placeholder)

> *This is to certify that the major project report entitled **"KRUSHI SAMRUDDHI ODISHA AI: Village-Level Agricultural Decision Support System Using GIS, Machine Learning, Reinforcement Learning and Deep Learning"** is a bona fide record of original software engineering and applied artificial intelligence research carried out in partial fulfillment of the requirements for the degree of **Master of Computer Applications (MCA)**.*
>
> **Project Guide:** ___________________________  
> **Head of Department:** ______________________  
> **External Examiner:** _______________________

---

## 3. Declaration

I hereby declare that the project work entitled **"Krushi Samruddhi Odisha AI"** is an authentic implementation developed and experimentally evaluated without fabrication of datasets, geographic boundaries, weather observations, or machine-learning metrics. All external datasets, open meteorological services, and research publications are duly acknowledged and cited.

---

## 4. Acknowledgement

Sincere gratitude is extended to the faculty and project supervisors for their academic guidance, and to the open scientific data initiatives of the **Survey of India**, **Office of the Registrar General & Census Commissioner (India)**, **Directorate of Economics & Statistics (Ministry of Agriculture & Farmers Welfare)**, **NASA Langley Research Center (POWER Project)**, **Open-Meteo**, and the open plant-pathology research community (**RiceLeafDiseaseBD**, **PlantVillage**, and **PlantDoc**).

---

## 5. Abstract

Agriculture supports the majority of rural livelihoods across Odisha's 49,413 villages, yet smallholder farmers and extension officers contend with erratic monsoon rainfall, heat waves, coastal cyclonic events, nutrient leaching, and foliar crop diseases. Existing digital portals remain fragmented across district-level reports and English-only interfaces. This thesis presents **Krushi Samruddhi Odisha AI**, an integrated, Odia-first (`ଓଡ଼ିଆ` + `English`) village-level agricultural decision-support platform built on **React 19**, **Flask**, **MySQL 8.0 (`utf8mb4`)**, **GeoPandas/Leaflet**, **XGBoost**, **Stable-Baselines3**, and **PyTorch (`timm`)**.

The platform connects all **30 Odisha districts**, **318 blocks**, **7,283 Gram Panchayats**, and **49,413 villages** (`49,250` verified against Census 2011 and `48,749` linked 1-to-1 to Survey of India `EPSG:4326` village boundaries). Live Open-Meteo forecasts and MySQL fallback caching drive agro-meteorological risk advisories. Four distinct AI modules are implemented and empirically evaluated: (1) an **XGBoost** crop-yield estimator trained on `13,517` audited Odisha DES APY + NASA POWER seasonal records (`Held-Out Test R² = 0.9438`, `MAE = 0.9387 t/ha`, with calibrated 80% quantile bounds); (2) a **Simulation-Based Reinforcement Learning** (`DQN`, `PPO`, `A2C`) crop-water-nutrient policy (`Champion DQN Mean Reward = 9.4852 ± 0.0147`, reducing simulated nitrate leaching events by `42%` over fixed calendar scheduling); (3) **EfficientNet-B0** (`Test Acc = 83.10%`, `Macro F1 = 82.89%`) and (4) **MobileNetV3-Large** (`Test Acc = 83.30%`, `Macro F1 = 83.24%`, `26.61 ms` latency) leaf-disease classifiers across **50 canonical `Crop | Disease` classes** with **Grad-CAM** visual saliency; and **SATHI**, a context-aware Odia-first conversational assistant.

---

## 6. Introduction

Odisha spans ten distinct agro-climatic zones—from the East and South Eastern Coastal Plains to the Eastern Ghat High Lands and North Western Plateau—cultivating paddy (rice), pulses (moong, urad, arhar), oilseeds (groundnut, sesamum, mustard), millets (ragi), maize, potato, vegetables, and sugarcane. Effective agricultural decision-making requires granular alignment between administrative identity (Local Government Directory and Census codes), spatial polygon boundaries, real-time village weather, and localized agronomic intelligence delivered in **Odia**.

---

## 7. Problem Statement

1. **Spatial-Administrative Fragmentation:** Official LGD village directories, Census 2011 codes, and Survey of India shapefiles use differing naming conventions and projections (`LCC_WGS84` vs `EPSG:4326`).
2. **Meteorological & Advisory Gap:** Farmers lack hyperlocal village-coordinate forecasts translated into actionable Odisha agro-weather risk alerts.
3. **Opaque AI Prototypes:** Many academic prototypes either hardcode dummy dashboards, leak train/test duplicates in image classification, or mischaracterize standard regression as reinforcement learning.
4. **Linguistic Barrier:** Rural stakeholders require native **Odia Unicode** interfaces and conversational support (`SATHI`).

---

## 8. Existing System vs 9. Proposed System

| Dimension | Existing Fragmented Portals | Proposed Krushi Samruddhi Odisha AI |
| :--- | :--- | :--- |
| **Granularity** | State or coarse district PDFs | 4-tier cascade down to **49,413 individual villages** |
| **GIS Integration** | Static raster maps | Interactive `EPSG:4326` 30-district + $O(1)$-indexed LGD village polygons |
| **Language** | English-only | Complete **Odia (`or`)** + **English (`en`)** `i18next` + **SATHI** Odia chat |
| **Yield Estimation** | Point guesses without weather or bounds | Temporal-split **XGBoost** + 80% `P10–P90` quantile intervals |
| **Resource Policy** | Static calendar irrigation rules | Multi-seed evaluated **Simulation-Based RL** (`DQN`/`PPO`/`A2C`) |
| **Disease Screening** | Single black-box CNN | Dual **EfficientNet-B0 + MobileNetV3-Large** (50 classes) + **Grad-CAM** |

---

## 10. Objectives & 11. Scope

All 12 core project objectives (`OBJ-01` through `OBJ-12`) defined in the Product Requirements Document ([docs/PRD.md](PRD.md)) were implemented within scope, covering 12 functional screens, RBAC security across 4 roles, live Open-Meteo + MySQL fallback weather, 4 trained AI models, SATHI tool-calling assistant, and CSV/Excel/PDF reporting.

---

## 12. Literature Review

Recent peer-reviewed studies establish the scientific foundation for geospatial and AI-enabled agriculture in Odisha and India:
1. **Gumma et al. (2025)** demonstrated geospatial suitability mapping for millets within upland rice ecosystems of Odisha (*Journal of Agriculture and Food Research*, DOI: `10.1016/j.jafr.2024.101593`), motivating district- and block-level spatial integration.
2. **Behera et al. (2025)** analyzed monsoon rainfall trends and change-point impacts on Kharif paddy productivity across Odisha (*Scientific Reports*, Nature, `s41598-025-01346-y`), underscoring the necessity of coupling seasonal precipitation anomalies with yield models.
3. **Satapathy, Dietrich & Ramadas (2024)** developed regional agricultural drought monitoring and early warning indices (*Environmental Monitoring and Assessment*, DOI: `10.1007/s10661-024-13265-y`), informing our agro-meteorological dry-spell alert rules.
4. **Chatterjee et al. (2025)** evaluated agricultural land suitability and water accessibility in Jeypore Block, Koraput, Odisha (*Environmental Monitoring and Assessment*, DOI: `10.1007/s10661-025-14252-7`), highlighting micro-regional irrigation constraints.
5. **De Clercq & Mahdi (2024)** investigated district-level rice yield prediction in India using climate reanalysis data (*Agricultural Systems*, DOI: `10.1016/j.agsy.2024.104099`), validating our pairing of DES district production records with satellite-assimilated reanalysis agroclimatology.
6. **Nikhil et al. (2024)** benchmarked ensemble tree and regression models for Indian crop-yield estimation (*Computers*, MDPI, DOI: `10.3390/computers13060137`).
7. **Allen et al. (1998)** (*FAO Irrigation and Drainage Paper No. 56*) formulated the crop-coefficient ($K_c$) evapotranspiration soil-water balance adopted in our Gymnasium RL environment.
8. **Tan & Le (2019)** (*EfficientNet*, ICML), **Howard et al. (2019)** (*MobileNetV3*, ICCV), and **Selvaraju et al. (2017)** (*Grad-CAM*, ICCV) established compound-scaled CNNs, lightweight mobile architectures, and gradient-weighted saliency visualization used in our 50-class plant disease module.

---

## 13. PRD, 14. TRD, 15. System Architecture, 16. SDD, 17. ERD & 18. DFD

Detailed engineering specifications and editable Mermaid diagrams are maintained in modular companion documents:
- Product Requirements: [docs/PRD.md](PRD.md)
- Technical Requirements: [docs/TRD.md](TRD.md)
- System Architecture: [docs/SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)
- Software Design: [docs/SDD.md](SDD.md)
- Entity Relationship Diagram (`17` MySQL tables): [docs/ERD.md](ERD.md)
- Data Flow Diagrams (Level 0 & Level 1): [docs/DFD.md](DFD.md)
- System Flowcharts (`13` workflows): [docs/SYSTEM_FLOWCHART.md](SYSTEM_FLOWCHART.md)

---

## 19. GIS Methodology & 20. Dataset Methodology

- **Survey of India Shapefile Processing:** `53,025` polygons in `LCC_WGS84` were validated via `GeoPandas`/`Shapely` (`20` invalid rings repaired via `make_valid`, `0` empty geometries), dissolved into `30` Odisha district boundaries (`EPSG:4326`), and indexed by `50,578` unique `Vill_LGD` keys (`48,749` exact 1:1 matches with MySQL villages; `98.66%` coverage).
- **LGD & Census Separation:** `49,250` verified 6-digit Census 2011 codes were mapped independently of `lgd_code`; `163` unresolved records remain `NULL` without guesswork ([docs/DATASET_DOCUMENTATION.md](DATASET_DOCUMENTATION.md)).

---

## 21. XGBoost Crop-Yield Methodology

Trained on `13,517` audited Odisha DES APY (`1997–2015`) + NASA POWER MERRA-2 seasonal meteorological records using leakage-free lagged historical priors ($t' < t$) and a strict chronological split (`Train <= 2011`: `11,321`; `Val 2012–2013`: `1,132`; `Held-Out Test 2014–2015`: `1,064`). Full methodology: [docs/ML_METHODOLOGY.md](ML_METHODOLOGY.md).

---

## 22. Reinforcement Learning Methodology

Modeled as a 10-stage FAO-56 soil-moisture and nutrient balance MDP (`OdishaCropManagementEnv`, 9D continuous state, 8 discrete actions) explicitly labeled `SIMULATION-BASED RL MODEL`. `PPO`, `DQN`, and `A2C` were trained for `45,000` steps across multiple seeds and benchmarked over `240` unseen test episodes against Random and Fixed-Calendar baselines ([docs/RL_METHODOLOGY.md](RL_METHODOLOGY.md)).

---

## 23. EfficientNet-B0 & 24. MobileNetV3-Large Methodology

Using the SHA-256 and perceptual-hash deduplicated split manifest (`plant_health_split_manifest_v1.csv`, `50` canonical `Crop | Disease` classes across 15 crops including 6 field-captured Rice classes), both `EfficientNet-B0` and `MobileNetV3-Large` underwent 3-epoch head warmup + 4-epoch top-stage cosine fine-tuning with label smoothing (`0.05`) and Grad-CAM hook integration ([docs/DEEP_LEARNING_METHODOLOGY.md](DEEP_LEARNING_METHODOLOGY.md)).

---

## 25. Implementation & 26. Application Screens

All **12 functional React screens** (`src/pages/`) and **SATHI (`SathiWidget.jsx`)** were implemented with full `react-i18next` Odia (`or`) and English (`en`) localization (`Noto Sans Oriya`):
1. **Screen 1 (`DashboardPage.jsx`):** Live MySQL KPIs (`30` districts, `318` blocks, `7,283` GPs, `49,413` villages), interactive Odisha GeoJSON preview, seasonal rainfall/crop Recharts, active alerts, audit feed, and AI status cards.
2. **Screen 2 (`LoginPage.jsx`):** Odisha Govt emblem, Username/Email, Password with Show/Hide toggle, Remember Me, Forgot Password modal, language toggle, and evaluation role quick-fill.
3. **Screen 3 (`AdminDataPage.jsx`):** Hierarchical District/Block/GP/Village CRUD, search, pagination, separate LGD & Census fields, and FK delete protection.
4. **Screen 4 (`VillageExplorerPage.jsx`):** Cascading village directory and bilingual intelligence profile uniting hierarchy, LGD, Census, coordinates, live weather, and district crop yields.
5. **Screen 5 (`GisMapPage.jsx`):** Interactive `EPSG:4326` Leaflet map with 30 Survey of India district boundaries, O(1) LGD village polygon overlay, Street/Satellite imagery, search, and spatial metadata.
6. **Screen 6 (`WeatherPage.jsx`):** Live Open-Meteo observations, 7-day forecast charts, IMD/OUAT agro-weather advisories, and explicit `REAL_LIVE` / `FORECAST` / `HISTORICAL` / `CACHED` badges.
7. **Screen 7 (`RiskAlertsPage.jsx`):** Active/Resolved tabs, weather-rule village scanner, officer-verified advisory creation, and resolution workflow.
8. **Screen 8 (`YieldAndRlPage.jsx`):** Dual studio for XGBoost Yield Estimation (`P10–P90` interval + benchmark chart) and Simulation-Based RL Resource Policy (`DQN` action + rationale + PPO/DQN/A2C benchmark chart).
9. **Screen 9 (`DiseaseDetectionPage.jsx`):** Drag-and-drop leaf upload, dual `EfficientNet-B0` + `MobileNetV3-Large` comparison, live **Grad-CAM** overlays, and OUAT-aligned safety advisories.
10. **Screen 10 (`ReportsPage.jsx`):** District GIS coverage, crop trends, alert pie chart, model registry table, and server-side `CSV`, `Excel (.xlsx)`, and `PDF` downloads.
11. **Screen 11 (`ProfilePage.jsx`):** Bilingual profile management, locked role field, language persistence, and password update.
12. **Screen 12 (`AdministrationPage.jsx`):** Admin-protected user CRUD, role matrix, AI training/registry dashboard, DB/GIS status, and security audit logs.

---

## 27. Testing & 28. Empirical Results

- **Automated Test Execution ([docs/TESTING_REPORT.md](TESTING_REPORT.md)):**
  - Frontend production build (`vite build`): **Passed (`1.58s`, `0` errors)**.
  - Static linter (`oxlint`): **Passed (`0` errors)**.
  - Backend/DB/GIS/Weather/AI/SATHI/Export/i18n `pytest` suite: **`11 / 11 Passed` (`21.04s`)**.
- **Summary of Actual Held-Out AI Model Metrics ([docs/MODEL_EVALUATION_REPORT.md](MODEL_EVALUATION_REPORT.md)):**
  - **XGBoost Yield Estimator (`N_test = 1,064`):** `MAE = 0.9387 t/ha`, `RMSE = 3.1894 t/ha`, `R² = 0.9438` (vs Mean Baseline `MAE = 5.6552 t/ha`, `R² = -0.0048`; Random Forest `MAE = 0.8799 t/ha`, `R² = 0.9532`; Ridge `RMSE = 2.8542 t/ha`, `R² = 0.9550`).
  - **RL Agro-Management Policy (`240` unseen episodes):** Champion `DQN` Mean Reward = `9.4852 ± 0.0147`, Yield Index = `0.8887`, Water = `169.9 mm`, Leaching = `0.22` (vs `PPO` `9.3064 ± 0.0121`, `A2C` `6.6120 ± 1.7800`, Fixed Calendar `1.6455 ± 0.5560`).
  - **EfficientNet-B0 (`50` classes, `N_test = 497`):** `Test Accuracy = 83.10%`, `Macro Precision = 84.86%`, `Macro Recall = 83.20%`, `Macro F1 = 82.89%`, `Latency = 40.81 ms`.
  - **MobileNetV3-Large (`50` classes, `N_test = 497`):** `Test Accuracy = 83.30%`, `Macro Precision = 85.38%`, `Macro Recall = 83.23%`, `Macro F1 = 83.24%`, `Latency = 26.61 ms` (`34.8%` faster).

---

## 29. Limitations

1. `664` of `49,413` Odisha villages (`1.34%`) have no matching LGD polygon in the Survey of India shapefile; the platform transparently reports missing coordinates rather than fabricating locations.
2. Crop-yield training data reflects district-season DES aggregates (`1997–2015`); plot-level micro-soil and pest variations require local Soil Health Card calibration.
3. The RL recommendation engine is trained on a documented agro-hydrological simulation (`SIMULATION-BASED RL MODEL`) and has not undergone multi-season wet-field trials.
4. CNN plant-disease predictions represent preliminary visual screening (`AI-GENERATED PRELIMINARY SCREENING`) trained on a stratified `1,800`-image balanced subset of the 50 canonical classes and require confirmation by an Agricultural Officer prior to chemical intervention.

---

## 30. Future Scope

1. Multi-state partitioning (`state_id`) to expand administrative and GIS pipelines across eastern and central India.
2. Integration of Sentinel-2 NDVI village parcel time-series and IoT soil-moisture probes to transition the RL agent from simulation to real-world offline RL.
3. Odia voice input/output (`ASR` + `TTS`) for hands-free SATHI field interaction.
4. Full-corpus multi-GPU fine-tuning across all `46,038` training images with quantized ONNX/TFLite offline mobile packaging.

---

## 31. Conclusion

**Krushi Samruddhi Odisha AI** demonstrates how official administrative directories, Survey of India village GIS boundaries, live meteorological APIs, gradient-boosted regression, reinforcement learning, explainable convolutional neural networks, and native Odia conversational interfaces can be unified into a rigorous, transparent, and socially relevant agricultural decision-support system for Odisha.

---

## 32. Verified References

1. Gumma, M. K., et al. (2025). Geospatial analysis to identify millet suitable areas in the upland rice ecosystem of Odisha. *Journal of Agriculture and Food Research*, https://doi.org/10.1016/j.jafr.2024.101593
2. Behera, S. B. B., et al. (2025). Monsoon rainfall trends and change point detection affecting kharif paddy ecosystems and gross primary productivity in Odisha. *Scientific Reports*, https://www.nature.com/articles/s41598-025-01346-y
3. Satapathy, T., Dietrich, J., & Ramadas, M. (2024). Agricultural drought monitoring and early warning at the regional scale using a remote sensing-based combined index. *Environmental Monitoring and Assessment*, https://doi.org/10.1007/s10661-024-13265-y
4. Chatterjee, T., Behera, D., Sethy, J., Goswami, S., & Ray, A. (2025). Revolutionising agricultural land suitability and water accessibility assessment using remote sensing: A case study of Jeypore Block, Koraput, Odisha. *Environmental Monitoring and Assessment*, https://doi.org/10.1007/s10661-025-14252-7
5. De Clercq, D., & Mahdi, A. (2024). Feasibility of machine learning-based rice yield prediction in India at the district level using climate reanalysis and remote sensing data. *Agricultural Systems*, https://doi.org/10.1016/j.agsy.2024.104099
6. Nikhil, U. V., Pandiyan, A. M., Raja, S. P., & Stamenkovic, Z. (2024). Machine Learning-Based Crop Yield Prediction in South India: Performance Analysis of Various Models. *Computers*, 13(6), 137, https://doi.org/10.3390/computers13060137
7. Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). *Crop Evapotranspiration — Guidelines for Computing Crop Water Requirements* (FAO Irrigation and Drainage Paper 56). Food and Agriculture Organization of the United Nations, Rome.
8. Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785–794, https://doi.org/10.1145/2939672.2939785
9. Tan, M., & Le, Q. V. (2019). EfficientNet: Rethinking Model Scaling for Convolutional Neural Networks. *Proceedings of the 36th International Conference on Machine Learning (ICML)*, PMLR 97:6105–6114.
10. Howard, A., Sandler, M., Chu, G., et al. (2019). Searching for MobileNetV3. *Proceedings of the IEEE/CVF International Conference on Computer Vision (ICCV)*, 1314–1324.
11. Selvaraju, R. R., Cogswell, M., Das, A., Vedantam, R., Parikh, D., & Batra, D. (2017). Grad-CAM: Visual Explanations from Deep Networks via Gradient-based Localization. *Proceedings of the IEEE International Conference on Computer Vision (ICCV)*, 618–626.
12. Raffin, A., Hill, A., Gleave, A., Kanervisto, A., Ernestus, M., & Dormann, N. (2021). Stable-Baselines3: Reliable Reinforcement Learning Implementations. *Journal of Machine Learning Research*, 22(268), 1–8.
13. Open-Meteo Meteorological API Documentation: https://open-meteo.com/en/docs
14. NASA Langley Research Center POWER Project (Agroclimatology Community): https://power.larc.nasa.gov/
