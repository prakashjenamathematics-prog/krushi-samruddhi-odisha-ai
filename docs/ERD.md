# Entity Relationship Diagram (ERD) — Krushi Samruddhi Odisha AI

## 1. Relational ER Diagram (MySQL 8.0 — 15 Tables)

```mermaid
erDiagram
    ROLES ||--o{ USERS : "assigns"
    DISTRICTS ||--o{ BLOCKS : "contains (1:M)"
    BLOCKS ||--o{ GRAM_PANCHAYATS : "contains (1:M)"
    GRAM_PANCHAYATS ||--o{ VILLAGES : "contains (1:M)"

    DISTRICTS ||--o{ USERS : "default_district"
    VILLAGES ||--o{ USERS : "default_village"

    VILLAGES ||--o{ WEATHER_DATA : "records (1:M)"
    VILLAGES ||--o{ RISK_ALERTS : "monitors (1:M)"
    USERS ||--o{ RISK_ALERTS : "creates"

    DISTRICTS ||--o{ AGRICULTURAL_RECORDS : "aggregates (1:M)"
    VILLAGES ||--o{ AGRICULTURAL_RECORDS : "optional_village"
    CROPS ||--o{ AGRICULTURAL_RECORDS : "categorizes (1:M)"

    DISTRICTS ||--o{ YIELD_PREDICTIONS : "estimates"
    VILLAGES ||--o{ YIELD_PREDICTIONS : "context"
    USERS ||--o{ YIELD_PREDICTIONS : "requests"

    VILLAGES ||--o{ RL_RECOMMENDATIONS : "context"
    USERS ||--o{ RL_RECOMMENDATIONS : "requests"

    VILLAGES ||--o{ DISEASE_PREDICTIONS : "context"
    USERS ||--o{ DISEASE_PREDICTIONS : "uploads"

    MODEL_REGISTRY ||--o{ MODEL_EVALUATIONS : "benchmarks (1:M)"

    USERS ||--o{ SATHI_CONVERSATIONS : "chats"
    VILLAGES ||--o{ SATHI_CONVERSATIONS : "context"

    USERS ||--o{ USER_ACTIVITY_LOGS : "generates (1:M)"

    ROLES {
        int role_id PK
        varchar role_name UK
        varchar role_name_or
        varchar description
        json permissions_json
    }
    USERS {
        int user_id PK
        int role_id FK
        varchar username UK
        varchar email UK
        varchar password_hash
        varchar full_name
        varchar full_name_or
        enum preferred_language
        int district_id FK
        int village_id FK
        boolean is_active
    }
    DISTRICTS {
        int district_id PK
        varchar district_name_en UK
        varchar district_name_or
        varchar lgd_district_code UK
        decimal latitude
        decimal longitude
    }
    BLOCKS {
        int block_id PK
        int district_id FK
        varchar block_name_en
        varchar block_name_or
        varchar lgd_block_code
    }
    GRAM_PANCHAYATS {
        int gp_id PK
        int block_id FK
        varchar gp_name_en
        varchar gp_name_or
        varchar lgd_gp_code
    }
    VILLAGES {
        int village_id PK
        int gp_id FK
        varchar village_name_en
        varchar village_name_or
        varchar lgd_code UK
        varchar census_code
        varchar gis_category
        decimal latitude
        decimal longitude
    }
    WEATHER_DATA {
        bigint weather_id PK
        int village_id FK
        date recorded_date
        datetime observed_at
        decimal temperature
        decimal rainfall
        decimal humidity
        decimal wind_speed
        varchar source
        enum data_type
    }
    RISK_ALERTS {
        bigint alert_id PK
        int village_id FK
        varchar alert_category
        enum severity
        varchar title_en
        text description_en
        boolean is_verified_advisory
        enum status
        int created_by FK
    }
    CROPS {
        int crop_id PK
        varchar crop_name_en UK
        varchar crop_name_or
        varchar crop_category
    }
    AGRICULTURAL_RECORDS {
        bigint record_id PK
        int district_id FK
        int village_id FK
        int crop_id FK
        int crop_year
        varchar crop_season
        decimal cultivated_area_ha
        decimal production_tonnes
        decimal yield_tonnes_per_ha
        decimal seasonal_rainfall_mm
    }
    MODEL_REGISTRY {
        int model_id PK
        varchar model_key UK
        varchar model_name
        enum model_type
        varchar algorithm
        varchar version
        enum status
    }
    MODEL_EVALUATIONS {
        int eval_id PK
        int model_id FK
        varchar split_name
        decimal mae
        decimal rmse
        decimal r2_score
        decimal accuracy
        decimal f1_macro
        decimal mean_reward
    }
    YIELD_PREDICTIONS {
        bigint prediction_id PK
        int district_id FK
        int village_id FK
        int user_id FK
        varchar crop_name
        decimal predicted_yield_t_ha
        varchar model_version
    }
    RL_RECOMMENDATIONS {
        bigint recommendation_id PK
        int village_id FK
        int user_id FK
        varchar crop_name
        varchar recommended_action_code
        boolean is_simulation_based
    }
    DISEASE_PREDICTIONS {
        bigint disease_pred_id PK
        int village_id FK
        int user_id FK
        varchar canonical_label
        decimal confidence
        varchar model_used
    }
    SATHI_CONVERSATIONS {
        bigint message_id PK
        varchar session_id
        int user_id FK
        int village_id FK
        enum language
        enum sender
        text message_text
    }
    USER_ACTIVITY_LOGS {
        bigint log_id PK
        int user_id FK
        varchar action_type
        varchar module_name
        datetime created_at
    }
```

## 2. Referential Integrity & Constraint Summary
- **Administrative Hierarchy (`1:M` Strict):** `districts (30) → blocks (318) → gram_panchayats (7,283) → villages (49,413)` enforced with `ON DELETE RESTRICT ON UPDATE CASCADE`.
- **Identifier Separation:** `villages.lgd_code` (`UNIQUE`) and `villages.census_code` (`INDEX idx_villages_census`) are stored in distinct columns.
- **Optional Context Links:** AI prediction tables (`yield_predictions`, `rl_recommendations`, `disease_predictions`, `sathi_conversations`) use nullable `village_id` and `user_id` foreign keys (`ON DELETE SET NULL`) so history persists safely even if user accounts are rotated.
