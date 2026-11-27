# Local Setup Quick Reference — Krushi Samruddhi Odisha AI

See full details in [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md).

## Quick Start Commands (Windows PowerShell)

```powershell
# 1. Initialize / Verify MySQL 8.0 Schema & 49,413 Odisha Villages + GIS Cache
cd PROJECT\backend
.\venv\Scripts\python.exe seed_database.py
.\venv\Scripts\python.exe build_gis_layers.py

# 2. Run Automated Backend, DB, GIS, Weather, AI & SATHI Test Suite
.\venv\Scripts\python.exe -m pytest tests/test_complete_system.py -v

# 3. Start Flask Backend API (Port 5000)
.\venv\Scripts\python.exe app.py

# 4. In a second terminal, start React/Vite Frontend (Port 5173)
cd PROJECT\frontend
npm.cmd run frontend
```

## Demo Credentials
- **Admin:** `admin` / `Admin@123`
- **Agricultural Officer:** `officer` / `Officer@123`
- **Researcher:** `researcher` / `Research@123`
- **Farmer:** `farmer` / `Farmer@123`
