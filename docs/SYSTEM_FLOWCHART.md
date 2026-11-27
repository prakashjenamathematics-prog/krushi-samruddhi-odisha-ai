# System Flowcharts — Krushi Samruddhi Odisha AI

## 1. Overall System Workflow
```mermaid
flowchart TD
    Start(["User Opens Application"]) --> AuthCheck{"JWT Session Valid?"}
    AuthCheck -- No --> Login["Screen 2: Login (Odia / English)"]
    Login --> VerifyDB{"Verify Bcrypt Hash & Active Status"}
    VerifyDB -- Invalid --> Login
    VerifyDB -- Valid --> LoadShell["Load RBAC Layout + District List + SATHI Widget"]
    AuthCheck -- Yes --> LoadShell
    LoadShell --> Modules["Navigate 12 Screens or Query SATHI"]
    Modules --> Audit["Log Activity in MySQL user_activity_logs"]
```

## 2. Authentication & Role Guard Flow
```mermaid
flowchart LR
    Req["Incoming API Request"] --> Extract["Extract Bearer JWT"]
    Extract --> Valid{"Signature & Expiry Valid?"}
    Valid -- No --> E401["Return HTTP 401 Unauthorized"]
    Valid -- Yes --> Lookup["Load User & Role from MySQL"]
    Lookup --> RoleCheck{"Role Allowed for Endpoint?"}
    RoleCheck -- No --> E403["Return HTTP 403 Forbidden"]
    RoleCheck -- Yes --> Exec["Execute Protected Business Logic"]
```

## 3. Administrative Hierarchy Cascade Flow
```mermaid
flowchart LR
    Odisha["State: Odisha"] --> Dist["Select District (30)"]
    Dist --> Blk["GET /api/blocks/district/<id> (318)"]
    Blk --> GP["GET /api/gps/block/<id> (7,283)"]
    GP --> Vill["GET /api/villages/gp/<id> (49,413)"]
    Vill --> Context["Set Global Village Context (Shared with GIS, Weather & SATHI)"]
```

## 4. Village Explorer Flow
```mermaid
flowchart TD
    SelectV["Select Village in Directory"] --> FetchV["GET /api/villages/<id>"]
    FetchV --> JoinSQL["Join Village + GP + Block + District + Cached Weather + Active Alerts + District Crops"]
    JoinSQL --> Render["Render Bilingual EN/Odia Profile + LGD & Census Codes"]
```

## 5. GIS Boundary Rendering Flow
```mermaid
flowchart TD
    SelectGis["Village Selected on GIS Screen"] --> HasLgd{"Village Has LGD Code?"}
    HasLgd -- No --> NoFab["Show Transparent Notice (Never Fabricate Boundary)"]
    HasLgd -- Yes --> LookupIdx["O(1) Lookup in village_lgd_index.json"]
    LookupIdx --> Found{"Polygon Found in ODISHA.shp?"}
    Found -- No --> NoFab
    Found -- Yes --> Reproj["Shapely Validation + PyProj LCC -> EPSG:4326"]
    Reproj --> FitBounds["Render GeoJSON Polygon & Leaflet fitBounds()"]
```

## 6. Weather Retrieval & Fallback Flow
```mermaid
flowchart TD
    WReq["GET /api/weather/<village_id>"] --> Coords{"Verified Lat/Lon Present?"}
    Coords -- No --> Unavail["Return coordinates_missing (UNAVAILABLE)"]
    Coords -- Yes --> CacheHit{"Fresh MySQL Cache (< 60 min)?"}
    CacheHit -- Yes --> ReturnCache["Return Cached Bundle"]
    CacheHit -- No --> CallOM["Query Open-Meteo Forecast API"]
    CallOM --> ApiOk{"HTTP 200 OK?"}
    ApiOk -- Yes --> Thresholds["Evaluate IMD/OUAT Agro-Weather Rules & Save to MySQL (REAL_LIVE)"]
    ApiOk -- No --> Fallback{"Older MySQL Observation Exists?"}
    Fallback -- Yes --> ReturnFallback["Return Cached Payload Labeled CACHED"]
    Fallback -- No --> Unavail
```

## 7. Agricultural Risk Alerts Flow
```mermaid
flowchart LR
    Trigger["Scan Village Weather OR Officer Form"] --> Eval["Check Rainfall / Heat / Humidity / Dry-Spell Rules"]
    Eval --> Badge["Tag WEATHER_RULE_ENGINE or OFFICER_ADVISORY"]
    Badge --> Store["Persist in MySQL risk_alerts (ACTIVE)"]
    Store --> Resolve["Officer Reviews & Marks RESOLVED"]
```

## 8. XGBoost Crop-Yield Prediction Flow
```mermaid
flowchart LR
    Input["District, Crop, Season, Area, Rain, Temp"] --> Enrich["Lookup OUAT Zone + Lagged Historical Priors + Rain Anomaly %"]
    Enrich --> Transform["ColumnTransformer (OneHot + StandardScaler)"]
    Transform --> Point["XGBoost Point Estimate (t/ha)"]
    Transform --> Quant["Quantile Regressors (P10 & P90 Bounds)"]
    Point & Quant --> SavePred["Log to yield_predictions & Return JSON"]
```

## 9. RL Policy Training Flow
```mermaid
flowchart LR
    Env["OdishaCropManagementEnv (9D State, 8 Actions)"] --> Algos["Train PPO, DQN, A2C Across Multiple Seeds"]
    Algos --> EvalSeeds["Evaluate 240 Episodes vs Random & Fixed-Calendar Baselines"]
    EvalSeeds --> SelectChamp["Select Highest-Reward Policy (DQN) & Sync model_registry"]
```

## 10. RL Recommendation Inference Flow
```mermaid
flowchart LR
    Cond["Crop, Stage, Moisture, Rain, Temp, Soil, Irrigation"] --> Validate["Validate Numeric Bounds"]
    Validate --> Encode["Normalize 9D Observation Vector"]
    Encode --> Policy["Champion DQN Policy Predicts Action"]
    Policy --> Guard["Apply Rainfed Feasibility Guardrail & Bilingual Rationale"]
    Guard --> Output["Return Action + SIMULATION-BASED RL Badge"]
```

## 11. EfficientNet-B0 & 12. MobileNetV3-Large Training & Inference Flows
```mermaid
flowchart TD
    Manifest["Audited Leakage-Safe Split Manifest (50 Canonical Classes)"] --> Preproc["Resize 224x224 + Train Augmentation + ImageNet Norm"]
    Preproc --> Eff["EfficientNet-B0: 3-Epoch Head Warmup + 4-Epoch Top-Block Fine-Tune"]
    Preproc --> Mob["MobileNetV3-Large: 3-Epoch Head Warmup + 4-Epoch Top-Block Fine-Tune"]
    Eff & Mob --> TestEval["Evaluate on Unseen TEST Split (Accuracy, Macro P/R/F1, Confusion Matrix)"]
    TestEval --> LiveAPI["POST /api/predict/disease -> Dual Softmax + Grad-CAM Overlay + Safety Advisory"]
```

## 13. Reports & Multi-Format Export Flow
```mermaid
flowchart LR
    Filters["Select District, Crop & Export Dataset"] --> QueryDB["Run Parameterized MySQL Aggregations"]
    QueryDB --> Charts["Render Recharts Line, Bar & Pie Visuals"]
    QueryDB --> ExportFmt{"Requested Format?"}
    ExportFmt -- CSV --> CsvOut["UTF-8 BOM CSV Stream"]
    ExportFmt -- XLSX --> XlsxOut["OpenPyXL Workbook Download"]
    ExportFmt -- PDF --> PdfOut["ReportLab Landscape PDF Table"]
```
