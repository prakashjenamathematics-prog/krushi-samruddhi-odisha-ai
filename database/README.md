# Database Architecture & Setup — Krushi Samruddhi Odisha AI

## Overview

The system uses **MySQL 8.0** (`utf8mb4` / `utf8mb4_unicode_ci`) to store bilingual (English + Odia Unicode) administrative master records, geospatial centroids, weather observations, agricultural risk alerts, historical crop records, AI model registry & evaluations, prediction logs, SATHI conversational history, RBAC users, and system audit logs.

## Directory Layout

- `schema.sql` — Canonical MySQL 8.0 DDL (`CREATE DATABASE IF NOT EXISTS`, all 15 relational tables, foreign keys, unique constraints, and performance indexes).
- `migrations/001_complete_schema_upgrade.sql` — Idempotent stored-procedure migration that upgrades legacy `*_od` column names to `*_or` and adds missing columns without deleting or overwriting existing records.
- `update_district_odia.sql`, `update_gp_odia_verified.sql`, `update_rasulpur_gp_odia.sql` — Verified Odia Unicode administrative name updates.
- `seed_database.py` (located in `../backend/seed_database.py`) — Safe idempotent loader that restores all **30 Odisha districts**, **314+ blocks**, **7,283 Gram Panchayats**, and **49,413 villages** (including **49,250 verified Census 2011 codes** and **48,749 Survey of India WGS84 village centroids**), default RBAC roles/accounts, and model registry entries.

## Quick Initialization

```powershell
cd PROJECT\backend
venv\Scripts\python.exe seed_database.py
```

No existing rows are ever truncated or deleted; `INSERT IGNORE` / `ON DUPLICATE KEY UPDATE` semantics preserve referential integrity.
