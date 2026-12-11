# Free 24×7 Cloud Deployment Guide (No Credit Card Required)
## Stack: MongoDB Atlas Free M0 (AWS Mumbai) + Hugging Face Spaces (16 GB RAM Docker)

Everything in this repository is **100% cloud-ready**:
- `PROJECT/Dockerfile` builds the React 19 + Vite frontend and serves it directly alongside the 14-blueprint Flask API, CPU PyTorch Dual-CNN, XGBoost (`55.5 MB`), and DQN RL policy on port `7860`.
- `PROJECT/backend/database.py` connects directly to **MongoDB Atlas** using a pooled `pymongo.MongoClient` with `certifi` TLS verification, `2dsphere` geospatial indexing across 48,749 Odisha villages, and atomic sequence counters.
- `PROJECT/database/migrate_mysql_to_mongodb.py` migrates all 18 local tables (`64,579` rows) into MongoDB Atlas with Extended Reference denormalization and all 71 indexes automatically.

---

## Step 1: MongoDB Atlas Database (Already Provisioned & Migrated!)

1. **Cluster:** Free M0 (`AWS ap-south-1` Mumbai, MongoDB 8.0) — database `krushi_samruddhi_odisha`.
2. **Network Access:** Ensure `0.0.0.0/0` is allowed in MongoDB Atlas **Network Access** so cloud containers (Hugging Face Spaces / Render) can connect over TLS.
3. **Database User:** Use a least-privilege user scoped to `readWrite` + `dbAdmin` on `krushi_samruddhi_odisha`.
4. **If re-migrating from a fresh local MySQL instance:**
   ```powershell
   cd "c:\Users\praka\OneDrive - presidencyuniversity.in\MINI_PROJECT\PROJECT"
   .\backend\venv\Scripts\python.exe database\migrate_mysql_to_mongodb.py
   ```

---

## Step 2: Create Your Free Hugging Face Space (16 GB RAM, No Card)

1. Sign in / create a free account at **https://huggingface.co/join**.
2. Go to **https://huggingface.co/new-space**:
   - **Space name:** `krushi-samruddhi-odisha-ai`
   - **License:** `mit`
   - **Space SDK:** Select **Docker** → choose **Blank**
   - **Space hardware:** **CPU basic · 2 vCPU · 16 GB RAM · Free**
   - **Visibility:** Public
   - Click **Create Space**.

---

## Step 3: Add Space Secrets (Settings → Variables and secrets)

Inside your new Space, click **Settings** → scroll to **Variables and secrets** → click **New secret** for each:

| Secret Name | Value |
| :--- | :--- |
| `MONGODB_URI` | Your MongoDB Atlas SRV connection string (`mongodb+srv://...`) |
| `MONGODB_DB_NAME` | `krushi_samruddhi_odisha` |
| `JWT_SECRET_KEY` | Any long random string (48+ random letters/numbers) |
| `GEMINI_API_KEY` | Your Google Gemini API key *(optional — local Dual-CNN & SATHI work without it)* |

*(Note: `SERVE_FRONTEND=true`, `ALLOW_IFRAME_EMBED=true`, and `PORT=7860` are already pre-configured inside `Dockerfile`!)*

---

## Step 4: Push Your Project to Hugging Face Spaces

1. Create a Hugging Face **Write Access Token** at **https://huggingface.co/settings/tokens** (click **Create new token** → **Write**).
2. Add the Hugging Face Space remote and push (with Git LFS enabled for `.joblib` / `.pt` model artifacts):

```powershell
cd "c:\Users\praka\OneDrive - presidencyuniversity.in\MINI_PROJECT\PROJECT"
git lfs install
git lfs track "*.joblib" "*.pt" "*.zip" "*.geojson"
git remote add hf https://huggingface.co/spaces/<YOUR_HF_USERNAME>/krushi-samruddhi-odisha-ai
git push hf main
```
*(When Git prompts for a password, paste your Hugging Face **Write Token**.)*

---

## Step 5: Verify Your Live 24×7 Website!

Wait ~4–6 minutes for Hugging Face to finish building the Docker image (watch the **Logs** tab). Once status turns **Running**, your live public URLs are:

- **Direct Fullscreen App:** `https://<YOUR_HF_USERNAME>-krushi-samruddhi-odisha-ai.hf.space`
- **Health Check:** `https://<YOUR_HF_USERNAME>-krushi-samruddhi-odisha-ai.hf.space/api/health`
- **MongoDB Atlas Check:** `https://<YOUR_HF_USERNAME>-krushi-samruddhi-odisha-ai.hf.space/api/database-test`

### Production Connection Pool Monitoring (MongoDB Atlas)
In MongoDB Atlas → **Metrics**, monitor `Connections` (`connections.current`) and `Opcounters` after deployment. Because `backend/database.py` uses a singleton `MongoClient` with `maxPoolSize=20` per Gunicorn worker (`2 workers × 20 = max 40 connections`), the app stays comfortably below the M0 free-tier 500-connection limit.
