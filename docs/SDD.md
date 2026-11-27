# Software Design Document (SDD) — Krushi Samruddhi Odisha AI

## 1. Introduction, 2. Purpose & 3. Scope
This Software Design Document defines the modular architecture, component responsibilities, database schema design, spatial processing pipeline, AI inference services, authentication workflows, and error-handling design of **Krushi Samruddhi Odisha AI**.

## 4. Architectural Style
The system implements a **Layered Service-Oriented 3-Tier Architecture**:
1. **Presentation Layer (`PROJECT/frontend/`):** React 19 Single-Page Application with `AppContext` state management, `react-router-dom` protected routing, `react-i18next` localization, `Recharts` analytics, `React-Leaflet` GIS rendering, and the `SathiWidget` conversational interface.
2. **Application & Intelligence Layer (`PROJECT/backend/`):** Flask application factory (`create_app`) organized into 12 modular route blueprints backed by 4 domain services (`security.py`, `weather_service.py`, `ai_service.py`, `sathi_service.py`).
3. **Data & Artifact Persistence Layer (`MySQL 8.0` + `GIS Cache` + `ML Artifacts`):** Normalized 15-table MySQL `utf8mb4` database paired with serialized model artifacts (`.joblib`, `.zip`, `.pt`) and indexed GeoJSON/Shapefile assets.

## 5. Component Design & 6. Frontend Architecture
- `src/i18n/`: Initializes Odia (`or`) and English (`en`) translation catalogs with persistent `localStorage` state.
- `src/context/AppContext.jsx`: Centralizes user session, JWT lifecycle, cascading `District → Block → GP → Village` selection, and toast notifications so village context automatically propagates across Explorer, GIS, Weather, AI modules, and SATHI.
- `src/components/Layout.jsx` & `UI.jsx`: Reusable Sidebar, Topbar, Breadcrumbs, `KpiCard`, `PasswordInput` (with mandatory visibility eye toggle), `RoleBadge`, `StatusBadge`, `Modal`, and `LocationCascadeBar`.
- `src/pages/*`: 12 dedicated screen components corresponding 1-to-1 with functional specifications.

## 7. Backend Architecture
- **Blueprints:** `auth_bp`, `district_bp`, `block_bp`, `gp_bp`, `village_bp`, `gis_bp`, `weather_bp`, `alert_bp`, `ai_bp`, `sathi_bp`, `report_bp`, `admin_bp`.
- **Thread-Safe Lazy Model Loading (`services/ai_service.py`):** Uses a re-entrant lock (`_LOCK`) so XGBoost pipelines, Stable-Baselines3 policies, and PyTorch `timm` CNN weights are loaded once into memory on first inference and reused across requests.

## 8. Database Architecture
Uses MySQL 8.0 `InnoDB` with `utf8mb4_unicode_ci` collation, strict foreign keys (`ON DELETE RESTRICT` on administrative hierarchy to prevent accidental cascading loss of 49,413 villages; `ON DELETE SET NULL` on optional audit/history references), composite unique keys, and B-tree indexes on high-cardinality filter columns.

## 9. GIS Architecture
- **Offline Build (`build_gis_layers.py`):** Reads Survey of India `ODISHA.shp` (`LCC_WGS84`), repairs 20 self-intersecting rings via `shapely.validation.make_valid`, dissolves 53,025 polygons into 30 district MultiPolygons (`odisha_districts_epsg4326.geojson`), and writes `village_lgd_index.json` (`50,578` unique `Vill_LGD → shape_index` entries).
- **Runtime Delivery (`gis_routes.py`):** Resolves `village_id → lgd_code → shape_index` in $O(1)$ time, reprojecting individual village rings via `pyproj.Transformer` to `EPSG:4326`.

## 10. ML Architecture (XGBoost Crop-Yield)
`ColumnTransformer` (`OneHotEncoder` for District, Crop, Season, Agro-Climatic Zone + `StandardScaler` for 12 numerical agro-meteorological and lagged historical features) feeding an `XGBRegressor` point estimator alongside two `reg:quantileerror` (`alpha=0.10, 0.90`) quantile models for 80% uncertainty bounds.

## 11. RL Architecture (Agricultural Decision Policy)
Custom `OdishaCropManagementEnv(gym.Env)` modeling 10 decadal crop-growth stages with FAO-56 $K_c$ evapotranspiration, soil-retention dynamics, nutrient uptake, and heavy-rain nitrate leaching penalties. Evaluated across `PPO`, `DQN`, and `A2C` via Stable-Baselines3; champion `DQN` policy deployed with rainfed safety guardrails.

## 12. Deep Learning Architecture (Plant Disease)
Two transfer-learning CNNs (`efficientnet_b0` and `mobilenetv3_large_100`) trained in two stages (frozen-backbone head warmup + top-stage cosine-annealed fine-tuning with label smoothing `0.05`) across 50 canonical `Crop | Disease` classes. Includes forward/backward hooks on `conv_head` for live **Grad-CAM** saliency overlay generation.

## 13. Authentication & 17. Security Design
- Passwords hashed with `bcrypt` (12 rounds; backward-compatible verification for PBKDF2 hashes).
- Stateless `HS256` JWT bearer tokens validated by `@auth_required` and `@roles_required`.
- Self-role modification explicitly intercepted and logged as `BLOCKED_ROLE_ESCALATION_ATTEMPT`.
- Uploaded leaf images verified for file extension, byte length (`<= 10 MB`), and Pillow image stream integrity before tensor conversion.

## 14. API & 15. Data Flow
Client requests attach `Authorization: Bearer <jwt>` via Axios interceptor → Flask CORS & Rate-Limiter → Route Blueprint → Service Layer (MySQL / GIS Cache / Open-Meteo / AI Artifact) → UTF-8 JSON response + asynchronous entry in `user_activity_logs`.

## 16. Error Handling, 18. Deployment, 19. Scalability & 20. Maintainability
Global Flask error handlers (`404`, `413`, `500`) guarantee structured JSON responses without leaking internal SQL queries or Python tracebacks. Modular separation between `routes/`, `services/`, `ml/`, `database/`, and `frontend/src/pages/` ensures clean maintainability and independent testability.
