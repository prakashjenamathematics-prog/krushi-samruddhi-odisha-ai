# Installation & Local Setup Guide — Krushi Samruddhi Odisha AI

## 1. Prerequisites
- **Python 3.11 (64-bit)**
- **Node.js 20+ and npm** (`npm.cmd` on Windows PowerShell)
- **MySQL Server 8.0** running on `127.0.0.1:3306`

---

## 2. Environment Configuration
Copy `.env.example` to `PROJECT/backend/.env` and set your local MySQL password and JWT secret:
```ini
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=krushi_samruddhi_odisha
JWT_SECRET_KEY=replace_with_a_strong_64_char_random_secret
```

---

## 3. Backend & Virtual Environment Setup
```powershell
cd PROJECT\backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 4. MySQL Database Initialization & GIS Layer Build
Run the idempotent database initializer (restores all 30 Odisha districts, 318 blocks, 7,283 GPs, 49,413 villages, RBAC accounts, crops, and model registry) followed by the vectorized GeoPandas GIS builder:
```powershell
cd PROJECT\backend
.\venv\Scripts\python.exe seed_database.py
.\venv\Scripts\python.exe build_gis_layers.py
```

---

## 5. (Optional) Re-Train AI Models from Scratch
Pre-trained, evaluated model artifacts are already saved in `PROJECT/ml/*/artifacts/`. To re-run training:
```powershell
cd PROJECT\backend
.\venv\Scripts\python.exe ..\ml\yield_prediction\train_yield_xgboost.py
.\venv\Scripts\python.exe ..\ml\recommendation_engine\train_rl_agents.py
.\venv\Scripts\python.exe ..\ml\plant_disease\train_disease_models.py
```

---

## 6. Frontend Setup & Startup
```powershell
cd PROJECT\frontend
npm.cmd install
```

### Start Backend (Terminal 1)
```powershell
cd PROJECT\backend
.\venv\Scripts\python.exe app.py
```
Backend listens at `http://127.0.0.1:5000` (verify `http://127.0.0.1:5000/api/health`).

### Start Frontend (Terminal 2)
```powershell
cd PROJECT\frontend
npm.cmd run frontend
```
Open `http://localhost:5173` in your browser!

---

## 7. Default Evaluation Accounts
| Role | Username | Password | Default Language |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `Admin@123` | Odia (`or`) |
| **Agricultural Officer** | `officer` | `Officer@123` | Odia (`or`) |
| **Researcher** | `researcher` | `Research@123` | English (`en`) |
| **Farmer** | `farmer` | `Farmer@123` | Odia (`or`) |

---

## 8. Troubleshooting
- **PowerShell `npm.ps1` Execution Policy Error:** Use `npm.cmd` instead of `npm` (e.g., `npm.cmd run build`, `npm.cmd run frontend`).
- **MySQL Connection Refused:** Confirm Windows service `MySQL80` is `Running` (`Get-Service MySQL80`) and verify `MYSQL_PASSWORD` in `PROJECT/backend/.env`.
