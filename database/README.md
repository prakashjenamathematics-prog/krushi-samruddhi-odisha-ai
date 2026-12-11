# Database Layer — MongoDB Atlas (`krushi_samruddhi_odisha`)

This project runs on **MongoDB Atlas (`MongoDB 8.0`)** with **19 collections** (`64,579+` records across 30 districts, 318 blocks, 7,283 Gram Panchayats, and 49,413 villages of Odisha) and **71 production indexes** including a **`2dsphere` GeoJSON spatial index** across 48,749 georeferenced villages.

## Architecture Highlights
- **Extended Reference Pattern:** Denormalized district/block/GP labels on child documents eliminate multi-table joins.
- **Native Geospatial Indexing:** `villages.location` (`GeoJSON Point`) indexed with `2dsphere` for instant `$geoNear` nearest-village GPS snapping.
- **Atomic Integer Sequences:** `counters` collection maintains backward-compatible numeric primary keys (`district_id`, `village_id`, `alert_id`, `message_id`, etc.).
- **Pooled TLS Client:** Configured in [`../backend/database.py`](../backend/database.py) using `pymongo` + `certifi`.

## Optional Migration Utility
If migrating a local MySQL 8.0 dump into a fresh MongoDB Atlas cluster, run:
```powershell
cd PROJECT
.\backend\venv\Scripts\python.exe database\migrate_mysql_to_mongodb.py
```
