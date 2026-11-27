# Data Flow Diagram (DFD) — Krushi Samruddhi Odisha AI

## 1. DFD Level 0 — Context Diagram

```mermaid
flowchart LR
    Farmer["Farmer (କୃଷକ)"]
    Officer["Agricultural Officer (କୃଷି ଅଧିକାରୀ)"]
    Researcher["Researcher (ଗବେଷକ)"]
    Admin["Administrator (ପ୍ରଶାସକ)"]

    System(("KRUSHI SAMRUDDHI\nODISHA AI\nDecision Support System"))

    OpenMeteo["Open-Meteo & NASA POWER\nWeather APIs"]

    Farmer -- "Village Selection, Leaf Image,\nOdia/EN SATHI Queries" --> System
    System -- "Localized Weather, Risk Alerts,\nYield/RL/Disease Guidance" --> Farmer

    Officer -- "Master Data Updates,\nVerified Risk Advisories" --> System
    System -- "Village GIS Coverage,\nAlert Dashboards & PDF Reports" --> Officer

    Researcher -- "Crop/Climate Parameters,\nEvaluation & Export Filters" --> System
    System -- "XGBoost/RL/CNN Metrics,\nCSV & Excel Exports" --> Researcher

    Admin -- "User/Role Management,\nSystem & Model Governance" --> System
    System -- "Audit Logs, DB/GIS Health,\nModel Registry Status" --> Admin

    System <-- "WGS84 Coordinates / Live & Archive Meteorology" --> OpenMeteo
```

---

## 2. DFD Level 1 — Detailed Process & Data Store Diagram

```mermaid
flowchart TD
    Users["Authenticated Users\n(Farmer / Officer / Researcher / Admin)"]

    P1["1.0 Authentication &\nRBAC Guard"]
    P2["2.0 Administrative\nMaster Management"]
    P3["3.0 Village Explorer\nAggregator"]
    P4["4.0 GIS Spatial\nProcessing Engine"]
    P5["5.0 Weather Retrieval,\nCache & Agro-Rules"]
    P6["6.0 Agricultural Risk\nAlert Management"]
    P7["7.0 XGBoost Crop-Yield\nEstimation"]
    P8["8.0 RL Agricultural\nPolicy Inference"]
    P9["9.0 Dual-CNN Leaf\nDisease & Grad-CAM"]
    P10["10.0 Reports, Analytics\n& Multi-Format Export"]
    P11["11.0 Administration &\nSATHI Orchestrator"]

    DS1[("D1: Administrative DB\n(districts, blocks, gps, villages)")]
    DS2[("D2: Weather Cache DB\n(weather_data)")]
    DS3[("D3: Risk Alerts DB\n(risk_alerts)")]
    DS4[("D4: Agro Records DB\n(crops, agricultural_records)")]
    DS5[("D5: Users, Roles & Logs\n(users, roles, user_activity_logs)")]
    DS6[("D6: Survey of India GIS\n(ODISHA.shp + EPSG:4326 Cache)")]
    DS7[("D7: AI Model Artifacts &\nmodel_registry")]
    DS8[("D8: Prediction & SATHI History\n(yield, rl, disease, sathi)")]

    Users <--> P1
    P1 <--> DS5

    P1 --> P2 & P3 & P4 & P5 & P6 & P7 & P8 & P9 & P10 & P11

    P2 <--> DS1
    P3 <-- "Hierarchy & Codes" --> DS1
    P3 <-- "Cached Weather & Crops" --> DS2 & DS4

    P4 <-- "O(1) LGD Index & GeoJSON" --> DS6
    P4 <-- "Village LGD Lookup" --> DS1

    P5 <-- "Coordinates" --> DS1
    P5 <--> DS2

    P6 <--> DS3
    P5 -- "Threshold Risks" --> P6

    P7 <-- "Priors & Model" --> DS4 & DS7
    P7 --> DS8

    P8 <-- "Champion DQN Policy" --> DS7
    P8 --> DS8

    P9 <-- "EfficientNet & MobileNetV3" --> DS7
    P9 --> DS8

    P10 <-- "Live Aggregations" --> DS1 & DS2 & DS3 & DS4 & DS7
    P11 <--> DS5 & DS7 & DS8
```
