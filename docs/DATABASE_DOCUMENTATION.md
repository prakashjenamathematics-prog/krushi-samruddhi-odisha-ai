# Database Documentation — Krushi Samruddhi Odisha AI

## 1. Database Engine & Configuration
- **RDBMS:** MySQL Community Server 8.0 (`InnoDB` transactional storage engine)
- **Schema Name:** `krushi_samruddhi_odisha`
- **Character Set & Collation:** `utf8mb4` / `utf8mb4_unicode_ci` (full support for 3-byte Odia Unicode script `U+0B00–U+0B7F`)
- **Connection Layer:** SQLAlchemy 2.x Engine (`pool_pre_ping=True`) + PyMySQL parameterized queries (`:param` / `%s` bindings)

## 2. Reconciled Schema Drift (Fixed During Audit)
In the legacy draft `schema.sql`, administrative tables used `*_od` suffixes (`district_name_od`, `village_name_od`) and omitted `census_code`, `lgd_block_code`, `lgd_gp_code`, and `created_at`, whereas all backend routes queried `*_or` and `census_code`.
- **Resolution:** Canonical `database/schema.sql` and idempotent stored-procedure migration `database/migrations/001_complete_schema_upgrade.sql` standardize all bilingual columns on `*_en` and `*_or` without dropping or truncating any existing records.

## 3. Complete Table Inventory & Verified Record Counts

| # | Table Name | Primary Key | Key Foreign Keys | Verified Initial Rows | Purpose |
| :- | :--- | :--- | :--- | ---: | :--- |
| 1 | `roles` | `role_id` | — | 4 | Administrator, Agricultural Officer, Researcher, Farmer |
| 2 | `users` | `user_id` | `role_id`, `district_id`, `village_id` | 4+ | Authenticated platform accounts with bcrypt hashes |
| 3 | `districts` | `district_id` | — | 30 | All 30 administrative districts of Odisha |
| 4 | `blocks` | `block_id` | `district_id` (`RESTRICT`) | 318 | Sub-district / CD blocks across Odisha |
| 5 | `gram_panchayats` | `gp_id` | `block_id` (`RESTRICT`) | 7,283 | Odisha Gram Panchayats with Odia names & LGD codes |
| 6 | `villages` | `village_id` | `gp_id` (`RESTRICT`) | 49,413 | Odisha villages (49,250 Census-verified, 48,749 WGS84 GIS-mapped) |
| 7 | `weather_data` | `weather_id` | `village_id` (`CASCADE`) | Dynamic | Cached Open-Meteo observations & payload snapshots |
| 8 | `risk_alerts` | `alert_id` | `village_id`, `created_by` | Dynamic | Active & resolved agro-meteorological and officer alerts |
| 9 | `crops` | `crop_id` | — | 39 | Canonical Odisha crops with Odia names & seasonal metadata |
| 10 | `agricultural_records` | `record_id` | `district_id`, `crop_id` | 7,800+ | Odisha DES APY + NASA POWER historical district-crop-season data |
| 11 | `model_registry` | `model_id` | — | 4 | XGBoost, RL Policy, EfficientNet-B0, MobileNetV3-Large metadata |
| 12 | `model_evaluations` | `eval_id` | `model_id` (`CASCADE`) | 9+ | Held-out test metrics (`MAE`, `RMSE`, `R²`, `F1`, `Reward`) |
| 13 | `yield_predictions` | `prediction_id` | `district_id`, `village_id`, `user_id` | Dynamic | Logged XGBoost crop-yield estimates & 80% intervals |
| 14 | `rl_recommendations` | `recommendation_id` | `village_id`, `user_id` | Dynamic | Logged RL irrigation & nutrient recommendations |
| 15 | `disease_predictions` | `disease_pred_id` | `village_id`, `user_id` | Dynamic | Logged CNN leaf-disease classifications |
| 16 | `sathi_conversations` | `message_id` | `user_id`, `village_id` | Dynamic | Persistent SATHI bilingual chat turns, tools used & ratings |
| 17 | `user_activity_logs` | `log_id` | `user_id` | Dynamic | Security & administrative audit trail |

## 4. Constraints & Indexing Strategy
- **Unique Constraints:** `districts(district_name_en)`, `blocks(district_id, block_name_en)`, `gram_panchayats(block_id, gp_name_en)`, `villages(lgd_code)`, `users(username)`, `users(email)`, `weather_data(village_id, recorded_date, data_type)`.
- **Performance Indexes:** `idx_blocks_district`, `idx_gp_block`, `idx_villages_gp`, `idx_villages_name_en`, `idx_villages_census`, `idx_weather_village_date`, `idx_alert_village_status`, `idx_agri_district_crop_year`, `idx_sathi_session`, `idx_activity_created`.
