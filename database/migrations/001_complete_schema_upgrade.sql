-- ============================================================================
-- MIGRATION 001: SAFE IDEMPOTENT UPGRADE FOR EXISTING KRUSHI SAMRUDDHI DATABASES
-- Preserves all existing records while reconciling *_od -> *_or column drift
-- and adding missing tables/columns if migrating from an older installation.
-- ============================================================================

USE krushi_samruddhi_odisha;
SET NAMES utf8mb4;

-- Safely reconcile column names on existing installations via dynamic SQL checks
DROP PROCEDURE IF EXISTS apply_migration_001;
DELIMITER $$
CREATE PROCEDURE apply_migration_001()
BEGIN
    -- districts: district_name_od -> district_name_or
    IF EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'districts' AND COLUMN_NAME = 'district_name_od')
       AND NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'districts' AND COLUMN_NAME = 'district_name_or') THEN
        ALTER TABLE districts CHANGE COLUMN district_name_od district_name_or VARCHAR(100);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'districts' AND COLUMN_NAME = 'lgd_district_code') THEN
        ALTER TABLE districts ADD COLUMN lgd_district_code VARCHAR(20) UNIQUE;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'districts' AND COLUMN_NAME = 'created_at') THEN
        ALTER TABLE districts ADD COLUMN created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP;
    END IF;

    -- blocks: block_name_od -> block_name_or
    IF EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'blocks' AND COLUMN_NAME = 'block_name_od')
       AND NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'blocks' AND COLUMN_NAME = 'block_name_or') THEN
        ALTER TABLE blocks CHANGE COLUMN block_name_od block_name_or VARCHAR(100);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'blocks' AND COLUMN_NAME = 'lgd_block_code') THEN
        ALTER TABLE blocks ADD COLUMN lgd_block_code VARCHAR(20);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'blocks' AND COLUMN_NAME = 'created_at') THEN
        ALTER TABLE blocks ADD COLUMN created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP;
    END IF;

    -- gram_panchayats: gp_name_od -> gp_name_or
    IF EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'gram_panchayats' AND COLUMN_NAME = 'gp_name_od')
       AND NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'gram_panchayats' AND COLUMN_NAME = 'gp_name_or') THEN
        ALTER TABLE gram_panchayats CHANGE COLUMN gp_name_od gp_name_or VARCHAR(150);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'gram_panchayats' AND COLUMN_NAME = 'lgd_gp_code') THEN
        ALTER TABLE gram_panchayats ADD COLUMN lgd_gp_code VARCHAR(20);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'gram_panchayats' AND COLUMN_NAME = 'created_at') THEN
        ALTER TABLE gram_panchayats ADD COLUMN created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP;
    END IF;

    -- villages: village_name_od -> village_name_or + census_code + gis_category + created_at
    IF EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'villages' AND COLUMN_NAME = 'village_name_od')
       AND NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'villages' AND COLUMN_NAME = 'village_name_or') THEN
        ALTER TABLE villages CHANGE COLUMN village_name_od village_name_or VARCHAR(150);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'villages' AND COLUMN_NAME = 'census_code') THEN
        ALTER TABLE villages ADD COLUMN census_code VARCHAR(20);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'villages' AND COLUMN_NAME = 'gis_category') THEN
        ALTER TABLE villages ADD COLUMN gis_category VARCHAR(50);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'villages' AND COLUMN_NAME = 'created_at') THEN
        ALTER TABLE villages ADD COLUMN created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP;
    END IF;
END$$
DELIMITER ;

CALL apply_migration_001();
DROP PROCEDURE IF EXISTS apply_migration_001;
