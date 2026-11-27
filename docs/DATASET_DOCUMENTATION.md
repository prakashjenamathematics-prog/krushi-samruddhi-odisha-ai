# Dataset Documentation — Krushi Samruddhi Odisha AI

## 1. Odisha Administrative, LGD, Census 2011 & GIS Master Datasets
- **Sources:**
  1. Local Government Directory (LGD) & Odisha Gram Panchayat/Village Bilingual Master (`PROJECT/backend/odia_mapping/village_odia_master.csv`, `gp_odia_master.csv`)
  2. Office of the Registrar General & Census Commissioner, India — Census 2011 Town & Village Directory (`DATASETS/PC11_TV_DIR.xlsx`, 23.3 MB)
  3. Survey of India Administrative Boundary Database (`DATASETS/GIS/ODISHA/ODISHA.shp`, 130.4 MB, `LCC_WGS84`)
- **Coverage:** Odisha State (`30` Districts, `318` Blocks, `7,283` Gram Panchayats, `49,413` Villages).
- **Data Quality & Reconciliation:**
  - `49,250` villages have verified 6-digit Census 2011 codes (`DIRECT_LGD_CENSUS_MATCH`); `160` LGD-unmatched and `3` ambiguous records were intentionally left `NULL` to prevent false linking.
  - `48,749` villages (`98.66%`) matched uniquely (`1:1`) to Survey of India polygons for WGS84 centroid extraction; `664` unmatched villages remain `NULL` without fabrication.

---

## 2. Odisha Crop Production & Historical Agroclimatology Dataset (XGBoost)
- **Dataset Files:**
  - `DATASETS/01_EXTERNAL_DATA/02_CROP_YIELD/odisha_crop_production_des_raw.csv`
  - `DATASETS/01_EXTERNAL_DATA/03_WEATHER/odisha_district_seasonal_weather_era5.csv`
  - `DATASETS/03_AUDITED/Crop_Yield/odisha_crop_yield_audited_v1.csv`
- **Sources & Licensing:**
  1. Directorate of Economics & Statistics (DES), Ministry of Agriculture & Farmers Welfare, Govt. of India (Open Government Data Platform India APY corpus, filtered strictly to `State_Name IN ('Odisha', 'Orissa')` — **zero other-state records included**).
  2. NASA Langley Research Center POWER Agroclimatology Archive (`community=AG`, MERRA-2 reanalysis `T2M`, `T2M_MAX`, `T2M_MIN`, `PRECTOTCORR`), open government scientific license.
- **Ingestion Timestamp & Time Period:** Ingested `2026-11-25`; covers crop years `1997–2015` across all `30` Odisha districts, `6` seasons (`Kharif`, `Rabi`, `Autumn`, `Winter`, `Summer`, `Whole Year`), and `39` crops.
- **Audit Summary:**
  - Initial Odisha APY rows: `13,575`
  - Missing/zero production or area & extreme reporting anomalies removed: `58`
  - Final audited Odisha records merged with seasonal meteorology: `13,517` (`0` duplicate `(District, Year, Season, Crop)` keys).
- **Target Variable:** `yield_t_ha` (`Production / Area`, tonnes per hectare).
- **Limitations:** District-season aggregation does not capture sub-village plot micro-variations in fertilizer application or localized pest outbreaks.

---

## 3. Multi-Source Plant Leaf Disease Image Corpus (EfficientNet-B0 & MobileNetV3-Large)
- **Component External Datasets (`DATASETS/01_EXTERNAL_DATA/01_PLANT_HEALTH/`):**
  1. **RiceLeafDiseaseBD:** Field-based annotated smartphone rice leaf dataset (`9,769` audited images across 6 Rice classes: `Blast`, `Brown Spot`, `Healthy`, `Leaf Smut`, `Rice Tungro`, `Sheath Blight`) — directly aligned with Odisha's staple paddy crop!
  2. **PlantVillage:** Controlled-background multi-crop foliar pathology dataset (`54,305` images).
  3. **PlantDoc:** In-the-wild field leaf disease dataset (`1,705` canonically mapped images; `846` unspecified leaf-only records excluded per `plant_health_class_policy_v1.csv`).
- **Deduplication & Leakage Audit (`DATASETS/09_REPORTS/`):**
  - `66,647` candidate files hashed with SHA-256 (`0` corrupt images; `72` exact duplicate extras and `11` train/test perceptual-hash leakage candidates resolved prior to splitting).
  - Final processed & stratified `70/15/15` split (`seed=42`, `plant_health_split_manifest_v1.csv`): **`65,779` total images** (`46,038` Train / `9,858` Validation / `9,883` Held-Out Test) across **50 canonical `Crop | Disease` classes** and **15 crops**.
  - **Executed Training Sub-Sample Policy:** Due to severe class imbalance (`5,507` images in `Orange | Citrus Greening` vs `65` in `Corn | Gray Leaf Spot`) and OneDrive Files On-Demand storage, deterministic class-balanced stratified sampling (`seed=42`, up to `36` train / `10` val / `10` test per canonical class = `1,800` Train, `500` Validation, `497` Held-Out Test across all `50` classes) was used for balanced, leakage-free training and evaluation.

---

## 4. Agronomic Simulation Environment Parameters (Reinforcement Learning)
- **Module:** `PROJECT/ml/recommendation_engine/agro_env.py` (`OdishaCropManagementEnv`)
- **Type:** `SIMULATION-BASED RL MODEL` (explicitly labeled across API, database, and UI).
- **Scientific Basis:** Crop coefficients ($K_c$), moisture depletion thresholds, and soil water retention factors calibrated from FAO Irrigation and Drainage Paper No. 56 (Allen et al., 1998) and OUAT Odisha crop management guidelines for 6 crop groups (`Rice`, `Maize`, `Pulses`, `Groundnut`, `Potato`, `Vegetables`) and 4 Odisha soil groups (`Sandy Loam`, `Red Lateritic`, `Alluvial`, `Black Clay`).
