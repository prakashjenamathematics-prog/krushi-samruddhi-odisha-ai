-- ============================================================================
-- KRUSHI SAMRUDDHI ODISHA AI
-- COMPLETE MYSQL 8.0 RELATIONAL DATABASE SCHEMA (UTF8MB4 / ODIA UNICODE READY)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS krushi_samruddhi_odisha
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE krushi_samruddhi_odisha;
SET NAMES utf8mb4;

-- ============================================================================
-- 1. ROLES & USERS (RBAC AUTHENTICATION)
-- ============================================================================

CREATE TABLE IF NOT EXISTS roles (
    role_id INT AUTO_INCREMENT PRIMARY KEY,
    role_name VARCHAR(50) NOT NULL UNIQUE,
    role_name_or VARCHAR(100),
    description VARCHAR(255),
    permissions_json JSON,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 2. ADMINISTRATIVE HIERARCHY: DISTRICTS -> BLOCKS -> GRAM PANCHAYATS -> VILLAGES
-- ============================================================================

CREATE TABLE IF NOT EXISTS districts (
    district_id INT AUTO_INCREMENT PRIMARY KEY,
    district_name_en VARCHAR(100) NOT NULL UNIQUE,
    district_name_or VARCHAR(100),
    lgd_district_code VARCHAR(20) UNIQUE,
    latitude DECIMAL(10,7),
    longitude DECIMAL(10,7),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS blocks (
    block_id INT AUTO_INCREMENT PRIMARY KEY,
    district_id INT NOT NULL,
    block_name_en VARCHAR(100) NOT NULL,
    block_name_or VARCHAR(100),
    lgd_block_code VARCHAR(20),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_blocks_district
        FOREIGN KEY (district_id) REFERENCES districts(district_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT uq_district_block UNIQUE (district_id, block_name_en)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS gram_panchayats (
    gp_id INT AUTO_INCREMENT PRIMARY KEY,
    block_id INT NOT NULL,
    gp_name_en VARCHAR(150) NOT NULL,
    gp_name_or VARCHAR(150),
    lgd_gp_code VARCHAR(20),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_gp_block
        FOREIGN KEY (block_id) REFERENCES blocks(block_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT uq_block_gp UNIQUE (block_id, gp_name_en)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS villages (
    village_id INT AUTO_INCREMENT PRIMARY KEY,
    gp_id INT NOT NULL,
    village_name_en VARCHAR(150) NOT NULL,
    village_name_or VARCHAR(150),
    lgd_code VARCHAR(50),
    census_code VARCHAR(20),
    gis_category VARCHAR(50),
    latitude DECIMAL(10,7),
    longitude DECIMAL(10,7),
    area_sq_km DECIMAL(12,4),
    population INT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_village_gp
        FOREIGN KEY (gp_id) REFERENCES gram_panchayats(gp_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT uq_village_lgd UNIQUE (lgd_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    role_id INT NOT NULL,
    username VARCHAR(80) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    full_name_or VARCHAR(150),
    phone VARCHAR(25),
    preferred_language ENUM('or', 'en') NOT NULL DEFAULT 'or',
    district_id INT NULL,
    village_id INT NULL,
    notifications_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_users_role
        FOREIGN KEY (role_id) REFERENCES roles(role_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_users_district
        FOREIGN KEY (district_id) REFERENCES districts(district_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_users_village
        FOREIGN KEY (village_id) REFERENCES villages(village_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 3. WEATHER INTELLIGENCE & CACHING
-- ============================================================================

CREATE TABLE IF NOT EXISTS weather_data (
    weather_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    village_id INT NOT NULL,
    recorded_date DATE NOT NULL,
    observed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    temperature DECIMAL(6,2),
    temp_min DECIMAL(6,2),
    temp_max DECIMAL(6,2),
    feels_like DECIMAL(6,2),
    rainfall DECIMAL(10,2),
    humidity DECIMAL(6,2),
    wind_speed DECIMAL(8,2),
    wind_direction INT,
    cloud_cover DECIMAL(6,2),
    pressure_hpa DECIMAL(8,2),
    weather_condition VARCHAR(100),
    sunrise VARCHAR(25),
    sunset VARCHAR(25),
    source VARCHAR(100) NOT NULL DEFAULT 'Open-Meteo',
    data_type ENUM('REAL_LIVE', 'FORECAST', 'HISTORICAL', 'CACHED', 'SIMULATED') NOT NULL DEFAULT 'REAL_LIVE',
    raw_payload JSON NULL,
    CONSTRAINT fk_weather_village
        FOREIGN KEY (village_id) REFERENCES villages(village_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT uq_village_weather_date_type UNIQUE (village_id, recorded_date, data_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 4. AGRICULTURAL RISK ALERTS
-- ============================================================================

CREATE TABLE IF NOT EXISTS risk_alerts (
    alert_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    village_id INT NOT NULL,
    alert_category VARCHAR(100) NOT NULL,
    severity ENUM('Low', 'Medium', 'High') NOT NULL,
    title_en VARCHAR(200) NOT NULL,
    title_or VARCHAR(255),
    description_en TEXT NOT NULL,
    description_or TEXT,
    source_type ENUM('WEATHER_RULE_ENGINE', 'OFFICER_ADVISORY', 'RESEARCH_MODEL') NOT NULL DEFAULT 'WEATHER_RULE_ENGINE',
    is_verified_advisory BOOLEAN NOT NULL DEFAULT FALSE,
    status ENUM('ACTIVE', 'RESOLVED') NOT NULL DEFAULT 'ACTIVE',
    alert_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at DATETIME NULL,
    created_by INT NULL,
    CONSTRAINT fk_alert_village
        FOREIGN KEY (village_id) REFERENCES villages(village_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_alert_creator
        FOREIGN KEY (created_by) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 5. CROPS & HISTORICAL AGRICULTURAL RECORDS (ODISHA DES + ERA5)
-- ============================================================================

CREATE TABLE IF NOT EXISTS crops (
    crop_id INT AUTO_INCREMENT PRIMARY KEY,
    crop_name_en VARCHAR(100) NOT NULL UNIQUE,
    crop_name_or VARCHAR(120),
    crop_category VARCHAR(60) NOT NULL DEFAULT 'Cereal',
    typical_seasons VARCHAR(120),
    water_requirement_mm INT,
    optimal_temp_min DECIMAL(5,2),
    optimal_temp_max DECIMAL(5,2),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS agricultural_records (
    record_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    district_id INT NOT NULL,
    village_id INT NULL,
    crop_id INT NOT NULL,
    crop_year INT NOT NULL,
    crop_season VARCHAR(40) NOT NULL,
    cultivated_area_ha DECIMAL(12,2) NOT NULL,
    production_tonnes DECIMAL(14,2) NOT NULL,
    yield_tonnes_per_ha DECIMAL(10,4) NOT NULL,
    seasonal_rainfall_mm DECIMAL(10,2),
    seasonal_mean_temp_c DECIMAL(6,2),
    data_source VARCHAR(150) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_agri_district
        FOREIGN KEY (district_id) REFERENCES districts(district_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_agri_village
        FOREIGN KEY (village_id) REFERENCES villages(village_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_agri_crop
        FOREIGN KEY (crop_id) REFERENCES crops(crop_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 6. AI MODEL REGISTRY, EVALUATIONS & PREDICTION LOGS
-- ============================================================================

CREATE TABLE IF NOT EXISTS model_registry (
    model_id INT AUTO_INCREMENT PRIMARY KEY,
    model_key VARCHAR(80) NOT NULL UNIQUE,
    model_name VARCHAR(150) NOT NULL,
    model_type ENUM('ML_YIELD', 'RL_DECISION', 'DL_DISEASE') NOT NULL,
    algorithm VARCHAR(100) NOT NULL,
    version VARCHAR(50) NOT NULL,
    dataset_name VARCHAR(200),
    trained_samples INT,
    features_json JSON,
    target_name VARCHAR(120),
    hyperparameters_json JSON,
    metrics_json JSON,
    artifact_path VARCHAR(255),
    model_size_mb DECIMAL(10,3),
    status ENUM('NOT TRAINED', 'DATASET REQUIRED', 'TRAINING', 'TRAINED', 'EVALUATED', 'DEPLOYED', 'FAILED') NOT NULL DEFAULT 'NOT TRAINED',
    limitations TEXT,
    trained_at DATETIME NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS model_evaluations (
    eval_id INT AUTO_INCREMENT PRIMARY KEY,
    model_id INT NOT NULL,
    split_name VARCHAR(50) NOT NULL,
    mae DECIMAL(12,6) NULL,
    rmse DECIMAL(12,6) NULL,
    r2_score DECIMAL(10,6) NULL,
    accuracy DECIMAL(10,6) NULL,
    precision_macro DECIMAL(10,6) NULL,
    recall_macro DECIMAL(10,6) NULL,
    f1_macro DECIMAL(10,6) NULL,
    mean_reward DECIMAL(12,4) NULL,
    std_reward DECIMAL(12,4) NULL,
    inference_ms DECIMAL(10,3) NULL,
    details_json JSON NULL,
    evaluated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_eval_model
        FOREIGN KEY (model_id) REFERENCES model_registry(model_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS yield_predictions (
    prediction_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    village_id INT NULL,
    district_id INT NULL,
    user_id INT NULL,
    crop_name VARCHAR(100) NOT NULL,
    crop_season VARCHAR(50) NOT NULL,
    cultivated_area_ha DECIMAL(12,2) NOT NULL,
    rainfall_mm DECIMAL(10,2),
    temperature_c DECIMAL(6,2),
    soil_type VARCHAR(80),
    irrigation_type VARCHAR(80),
    predicted_yield_t_ha DECIMAL(10,4) NOT NULL,
    predicted_total_tonnes DECIMAL(14,4) NOT NULL,
    uncertainty_low_t_ha DECIMAL(10,4),
    uncertainty_high_t_ha DECIMAL(10,4),
    model_version VARCHAR(60) NOT NULL,
    input_summary_json JSON,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_yield_village
        FOREIGN KEY (village_id) REFERENCES villages(village_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_yield_district
        FOREIGN KEY (district_id) REFERENCES districts(district_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_yield_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS rl_recommendations (
    recommendation_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    village_id INT NULL,
    user_id INT NULL,
    crop_name VARCHAR(100) NOT NULL,
    growth_stage VARCHAR(80) NOT NULL,
    soil_moisture_pct DECIMAL(6,2),
    rainfall_mm DECIMAL(10,2),
    temperature_c DECIMAL(6,2),
    soil_type VARCHAR(80),
    irrigation_available BOOLEAN,
    recommended_action_code VARCHAR(80) NOT NULL,
    recommended_action_en VARCHAR(255) NOT NULL,
    recommended_action_or VARCHAR(255),
    reason_en TEXT,
    reason_or TEXT,
    expected_outcome_json JSON,
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(60) NOT NULL,
    is_simulation_based BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_rl_village
        FOREIGN KEY (village_id) REFERENCES villages(village_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_rl_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS disease_predictions (
    disease_pred_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    village_id INT NULL,
    user_id INT NULL,
    crop_selected VARCHAR(80),
    predicted_crop VARCHAR(80) NOT NULL,
    predicted_disease VARCHAR(150) NOT NULL,
    canonical_label VARCHAR(200) NOT NULL,
    confidence DECIMAL(8,6) NOT NULL,
    model_used VARCHAR(80) NOT NULL,
    model_version VARCHAR(60) NOT NULL,
    secondary_model_json JSON NULL,
    image_filename VARCHAR(255),
    advisory_en TEXT,
    advisory_or TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_disease_village
        FOREIGN KEY (village_id) REFERENCES villages(village_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_disease_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 7. SATHI CONVERSATIONAL HISTORY & SYSTEM AUDIT LOGS
-- ============================================================================

CREATE TABLE IF NOT EXISTS sathi_conversations (
    message_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(80) NOT NULL,
    user_id INT NULL,
    village_id INT NULL,
    language ENUM('or', 'en') NOT NULL DEFAULT 'or',
    sender ENUM('user', 'sathi') NOT NULL,
    message_text TEXT NOT NULL,
    tools_used_json JSON NULL,
    feedback_rating TINYINT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sathi_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_sathi_village
        FOREIGN KEY (village_id) REFERENCES villages(village_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_activity_logs (
    log_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    username_snapshot VARCHAR(80),
    action_type VARCHAR(80) NOT NULL,
    module_name VARCHAR(80) NOT NULL,
    entity_type VARCHAR(80),
    entity_id VARCHAR(80),
    ip_address VARCHAR(64),
    details_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_log_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- 8. PERFORMANCE INDEXES
-- ============================================================================

CREATE INDEX idx_blocks_district ON blocks(district_id);
CREATE INDEX idx_gp_block ON gram_panchayats(block_id);
CREATE INDEX idx_villages_gp ON villages(gp_id);
CREATE INDEX idx_villages_name_en ON villages(village_name_en);
CREATE INDEX idx_villages_census ON villages(census_code);
CREATE INDEX idx_weather_village_date ON weather_data(village_id, recorded_date);
CREATE INDEX idx_alert_village_status ON risk_alerts(village_id, status);
CREATE INDEX idx_alert_severity ON risk_alerts(severity);
CREATE INDEX idx_agri_district_crop_year ON agricultural_records(district_id, crop_id, crop_year);
CREATE INDEX idx_yield_pred_created ON yield_predictions(created_at);
CREATE INDEX idx_rl_rec_created ON rl_recommendations(created_at);
CREATE INDEX idx_disease_pred_created ON disease_predictions(created_at);
CREATE INDEX idx_sathi_session ON sathi_conversations(session_id, created_at);
CREATE INDEX idx_activity_created ON user_activity_logs(created_at);
