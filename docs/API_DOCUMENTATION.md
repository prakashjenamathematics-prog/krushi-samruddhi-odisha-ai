# REST API Documentation — Krushi Samruddhi Odisha AI

Base URL: `http://127.0.0.1:5000/api`  
Encoding: `application/json; charset=utf-8` (`ensure_ascii = False` for native Odia Unicode)  
Authentication: `Authorization: Bearer <JWT_TOKEN>`

---

## 1. System & Health Endpoints
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Public | Service status & version |
| `GET` | `/api/health` | Public | API readiness probe (`{"status": "healthy"}`) |
| `GET` | `/api/database-test` | Public | Verifies live MySQL 8.0 connection to `krushi_samruddhi_odisha` |

## 2. Authentication & Profile Endpoints (`auth_bp`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/login` | Public (Rate-limited) | Validates username/email + password; returns JWT & user object |
| `POST` | `/api/auth/logout` | Bearer JWT | Logs logout event in `user_activity_logs` |
| `GET` | `/api/auth/profile` | Bearer JWT | Returns current user profile & role |
| `PUT` | `/api/auth/profile` | Bearer JWT | Updates name, Odia name, email, phone, language (`role_id` blocked with `403`) |
| `POST` | `/api/auth/change-password` | Bearer JWT | Verifies current password and stores new 12-round `bcrypt` hash |
| `POST` | `/api/auth/forgot-password` | Public (Rate-limited) | Logs institutional password reset request |

## 3. Administrative Hierarchy Endpoints (`district_bp`, `block_bp`, `gp_bp`, `village_bp`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/districts` | Public | Lists all 30 Odisha districts (`?q=` search supported) |
| `POST / PUT / DELETE` | `/api/districts[/<id>]` | Admin / Officer (`DELETE`: Admin) | Create, update, or delete district (`409` if child blocks exist) |
| `GET` | `/api/blocks` & `/api/blocks/district/<district_id>` | Public | Lists blocks filtered by district or search query |
| `POST / PUT / DELETE` | `/api/blocks[/<id>]` | Admin / Officer (`DELETE`: Admin) | Block CRUD with referential checks |
| `GET` | `/api/gram-panchayats` & `/api/gps/block/<block_id>` | Public | Paginated GP listing (`?district_id=&block_id=&q=&page=`) |
| `POST / PUT / DELETE` | `/api/gram-panchayats[/<id>]` | Admin / Officer (`DELETE`: Admin) | Gram Panchayat CRUD |
| `GET` | `/api/villages` | Public | Paginated search across 49,413 villages (`?district_id=&block_id=&gp_id=&q=&page=`) |
| `GET` | `/api/villages/<id>` | Public | Complete village profile (hierarchy, LGD, Census, coords, weather, alerts, district crops) |
| `GET` | `/api/villages/gp/<gp_id>` / `block/<id>` / `district/<id>` | Public | Preserved cascading village lookup endpoints |
| `POST / PUT / DELETE` | `/api/villages[/<id>]` | Admin / Officer (`DELETE`: Admin) | Village CRUD enforcing separate numeric LGD & Census codes |

## 4. GIS Spatial Endpoints (`gis_bp`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/gis/districts` | Public | Returns Survey of India dissolved 30-district `EPSG:4326` GeoJSON FeatureCollection |
| `GET` | `/api/gis/villages/<village_id>/boundary` | Public | Resolves `village_id -> lgd_code` and returns validated `EPSG:4326` polygon (`404` if unmapped) |
| `GET` | `/api/gis/village/<lgd_code>` | Public | Preserved O(1)-indexed LGD boundary lookup |
| `GET` | `/api/gis/metadata` | Public | Shapefile CRS/polygon audit and MySQL spatial coverage counts |

## 5. Weather Intelligence Endpoints (`weather_bp`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/weather` & `/api/weather/current` | Public | Live Open-Meteo weather + 7-day forecast + agro insights (`?village_id=&refresh=`) |
| `GET` | `/api/weather/<village_id>` & `/api/weather/village/<village_id>` | Public | Village-specific weather bundle with MySQL caching & offline `CACHED` fallback |
| `GET` | `/api/weather/forecast` | Public | 7-day daily agro-meteorological forecast |
| `GET` | `/api/weather/historical` | Public | Recent 7-day observations + historical district seasonal climatology |
| `GET` | `/api/weather/district/<district_id>` | Public | Representative district weather bundle |
| `GET` | `/api/weather/summary` & `/api/weather/trends` | Public | Recent village weather cache table & multi-year Odisha Kharif/Rabi trends |

## 6. Agricultural Risk Alert Endpoints (`alert_bp`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/alerts` | Public | Filter alerts by `status`, `severity`, `category`, `district_id`, `village_id`, `q` |
| `POST` | `/api/alerts` | Admin / Officer / Researcher | Create risk advisory (`is_verified_advisory=True` for Officer/Admin) |
| `PUT` | `/api/alerts/<id>` | Admin / Officer | Update alert details or status |
| `POST` | `/api/alerts/<id>/resolve` | Admin / Officer | Mark active alert as `RESOLVED` |
| `POST` | `/api/alerts/evaluate-village/<village_id>` | Optional JWT | Evaluates live village weather against IMD/OUAT rules and logs active alerts |

## 7. AI Model Inference & Registry Endpoints (`ai_bp`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/predict/yield` | Optional JWT (Rate-limited) | XGBoost yield (`t/ha`), total tonnes, and 80% quantile interval (`P10–P90`) |
| `GET` | `/api/predict/yield/metadata` & `/history` | Public | Odisha DES + NASA POWER test metrics & prediction history |
| `POST / GET` | `/api/recommendations/agriculture` | Optional JWT | `POST`: Champion RL (`DQN`) decision inference; `GET`: Multi-seed report & history |
| `POST` | `/api/predict/disease` | Optional JWT (Rate-limited) | `multipart/form-data` leaf scan (`EfficientNet-B0` + `MobileNetV3-Large` + `Grad-CAM`) |
| `GET` | `/api/predict/disease/metadata` & `/history` | Public | 50-class held-out evaluation report & disease scan history |
| `GET` | `/api/models/registry` | Public | Live MySQL `model_registry` + `model_evaluations` |

## 8. SATHI Assistant, Reports & Admin Endpoints (`sathi_bp`, `report_bp`, `admin_bp`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/sathi/chat` | Optional JWT | Context-aware Odia/English assistant invoking live project tools |
| `GET / DELETE` | `/api/sathi/history` | Optional JWT | Retrieve or clear session conversation history |
| `POST` | `/api/sathi/feedback` | Optional JWT | Record thumbs-up (`1`) / thumbs-down (`-1`) feedback |
| `GET` | `/api/dashboard/overview` | Public | Real-time MySQL KPI counts, charts, alerts, logs, and AI statuses |
| `GET` | `/api/reports/summary` | Public | District coverage, crop trends, alert distribution, and model benchmarks |
| `GET` | `/api/reports/export` | Optional JWT | Download `CSV`, `XLSX` (Excel), or `PDF` report (`?format=&report_type=`) |
| `GET / POST / PUT / PATCH` | `/api/admin/users...` | Administrator | User CRUD and account activation/deactivation |
| `GET` | `/api/admin/roles`, `/audit-logs`, `/system-status` | Administrator | Role matrix, security audit logs, and live DB/GIS/Model diagnostics |
