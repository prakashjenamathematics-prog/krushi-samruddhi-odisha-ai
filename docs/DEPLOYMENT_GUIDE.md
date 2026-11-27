# Deployment Guide — Krushi Samruddhi Odisha AI

> **Deployment Policy:** Prepared for local demonstration and private/cloud institutional deployment. No paid cloud services or public deployments are triggered without explicit owner approval.

## 1. Production Topology
```text
[HTTPS Browser] ---> [Nginx Reverse Proxy + Static SPA (frontend/dist)]
                             │
                             ├── /api/* ---> [Gunicorn / Waitress WSGI (Flask app:app, 4 workers)]
                             │                      │
                             │                      ├── [MySQL 8.0 (utf8mb4, TLS, Daily Backups)]
                             │                      ├── [Read-Only GIS Cache + ODISHA.shp]
                             │                      └── [Read-Only AI Artifacts (.joblib, .zip, .pt)]
```

## 2. Frontend Production Build
```powershell
cd PROJECT\frontend
$env:VITE_API_BASE_URL="/api"
npm.cmd run build
```
Serve the generated `PROJECT/frontend/dist/` directory via Nginx with SPA fallback (`try_files $uri $uri/ /index.html;`).

## 3. Backend Production Server
- **Linux (`gunicorn`):**
  ```bash
  gunicorn -w 4 -b 127.0.0.1:5000 --timeout 60 app:app
  ```
- **Windows Server (`waitress`):**
  ```powershell
  pip install waitress
  waitress-serve --listen=127.0.0.1:5000 --threads=8 app:app
  ```

## 4. MySQL 8.0 Production Hardening
1. Create a dedicated least-privilege MySQL user (`krushi_app`) restricted to `SELECT, INSERT, UPDATE, DELETE` on `krushi_samruddhi_odisha.*` (do not use `root` in production).
2. Schedule automated nightly backups:
   ```bash
   mysqldump --single-transaction --default-character-set=utf8mb4 krushi_samruddhi_odisha | gzip > backup_$(date +%F).sql.gz
   ```

## 5. Production Security Checklist
- Set a cryptographically random 64-byte `JWT_SECRET_KEY` in environment variables.
- Restrict `CORS_ORIGINS` to the exact HTTPS production domain.
- Ensure `debug=False` in Flask (already default in `app.py`).
- Mount `DATASETS/GIS/ODISHA/` and `PROJECT/ml/*/artifacts/` with read-only OS permissions for the web worker user.
