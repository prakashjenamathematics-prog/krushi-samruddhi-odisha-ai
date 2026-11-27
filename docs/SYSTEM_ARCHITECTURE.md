# System Architecture — Krushi Samruddhi Odisha AI

## 1. End-to-End Platform Architecture

```mermaid
flowchart TD
    subgraph Client["React 19 + Vite Frontend (Odia 'or' & English 'en' i18next)"]
        UI12["12 Functional Screens\n(Dashboard, Explorer, GIS, Weather, Alerts,\nYield/RL, Disease Scan, Reports, Admin)"]
        SathiUI["SATHI Conversational Drawer\n(Context-Aware Odia-First UI)"]
        AxiosClient["Axios API Client\n(JWT Bearer Interceptor)"]
        UI12 --> AxiosClient
        SathiUI --> AxiosClient
    end

    subgraph Backend["Flask 3.1 REST API Server (UTF-8 / Odia JSON)"]
        Gateway["CORS + Sliding-Window Rate Limiter + JWT/RBAC Middleware"]
        AdminSvc["Administrative & Village Service"]
        GisSvc["GIS Service (PyProj + Shapely + O(1) LGD Index)"]
        WeatherSvc["Weather Service (Open-Meteo + Cache + Agro Thresholds)"]
        RiskSvc["Agricultural Risk Alert Service"]
        XgbSvc["XGBoost Yield + Quantile Service"]
        RlSvc["RL Policy Service (Stable-Baselines3 DQN/PPO/A2C)"]
        DlSvc["Dual-CNN Disease Service (EfficientNet-B0 + MobileNetV3 + Grad-CAM)"]
        SathiSvc["SATHI Intent & Tool Router"]
        ReportSvc["Analytics & CSV / XLSX / PDF Export Service"]

        AxiosClient --> Gateway
        Gateway --> AdminSvc & GisSvc & WeatherSvc & RiskSvc & XgbSvc & RlSvc & DlSvc & SathiSvc & ReportSvc
        SathiSvc --> AdminSvc & WeatherSvc & RiskSvc & XgbSvc & RlSvc
    end

    subgraph Storage["Persistence, Spatial & Model Layer"]
        MySQL[("MySQL 8.0 Database\nkrushi_samruddhi_odisha\n(15 Tables, 49,413 Villages)")]
        Shp[("Survey of India ODISHA.shp\n+ EPSG:4326 District GeoJSON")]
        Artifacts[("Trained AI Artifacts\n(.joblib, .zip, .pt)")]
        ExtWeather["Open-Meteo & NASA POWER APIs"]
    end

    AdminSvc & RiskSvc & ReportSvc --> MySQL
    WeatherSvc <--> MySQL
    WeatherSvc <--> ExtWeather
    GisSvc --> Shp & MySQL
    XgbSvc & RlSvc & DlSvc --> Artifacts & MySQL
```

---

## 2. GIS Spatial Engineering Pipeline

```mermaid
flowchart LR
    RawShp["Survey of India Shapefile\nODISHA.shp (53,025 Polygons)\nCRS: LCC_WGS84 (Meters)"]
    Pyogrio["GeoPandas / Pyogrio\nVectorized Ingestion"]
    Validate["Shapely Topology Check\nis_valid / make_valid\n(20 Polygons Repaired)"]
    Dissolve["District Dissolve & Simplify\n30 Odisha Districts\nodisha_districts_epsg4326.geojson"]
    Index["O(1) LGD Hash Index\n50,578 Unique Vill_LGD Keys\nvillage_lgd_index.json"]
    Proj["PyProj Reprojection\nLCC_WGS84 -> EPSG:4326"]
    Api["Flask GIS Blueprint\n/api/gis/districts\n/api/gis/villages/<id>/boundary"]
    Map["React-Leaflet Interactive Map\n(District + Village Layers)"]

    RawShp --> Pyogrio --> Validate
    Validate --> Dissolve --> Api
    Validate --> Index --> Proj --> Api
    Api --> Map
```
