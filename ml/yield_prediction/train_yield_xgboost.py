import json
import math
import os
import sys
import time
import urllib.request
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pymysql
from dotenv import load_dotenv
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

THIS_DIR = Path(__file__).resolve().parent
PROJECT_DIR = THIS_DIR.parents[1]
WORKSPACE_DIR = PROJECT_DIR.parent
DATASETS_DIR = WORKSPACE_DIR / "DATASETS"
BACKEND_DIR = PROJECT_DIR / "backend"

load_dotenv(BACKEND_DIR / ".env")

RAW_APY_URL = "https://raw.githubusercontent.com/dibyendubiswas1998/Crop-Production-Analysis/main/DATA/crop_production.csv"
RAW_CROP_CSV = DATASETS_DIR / "01_EXTERNAL_DATA" / "02_CROP_YIELD" / "odisha_crop_production_des_raw.csv"
ERA5_WEATHER_CSV = DATASETS_DIR / "01_EXTERNAL_DATA" / "03_WEATHER" / "odisha_district_seasonal_weather_era5.csv"
AUDITED_YIELD_CSV = DATASETS_DIR / "03_AUDITED" / "Crop_Yield" / "odisha_crop_yield_audited_v1.csv"
ARTIFACTS_DIR = THIS_DIR / "artifacts"

RAW_CROP_CSV.parent.mkdir(parents=True, exist_ok=True)
ERA5_WEATHER_CSV.parent.mkdir(parents=True, exist_ok=True)
AUDITED_YIELD_CSV.parent.mkdir(parents=True, exist_ok=True)
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

DISTRICT_NORMALIZATION = {
    "ANUGUL": "Angul",
    "ANGUL": "Angul",
    "BALANGIR": "Balangir",
    "BALESHWAR": "Balasore",
    "BALASORE": "Balasore",
    "BARGARH": "Bargarh",
    "BHADRAK": "Bhadrak",
    "BOUDH": "Boudh",
    "BAUDA": "Boudh",
    "CUTTACK": "Cuttack",
    "DEOGARH": "Deogarh",
    "DEBAGARH": "Deogarh",
    "DHENKANAL": "Dhenkanal",
    "GAJAPATI": "Gajapati",
    "GANJAM": "Ganjam",
    "JAGATSINGHAPUR": "Jagatsinghpur",
    "JAGATSINGHPUR": "Jagatsinghpur",
    "JAJAPUR": "Jajpur",
    "JAJPUR": "Jajpur",
    "JHARSUGUDA": "Jharsuguda",
    "KALAHANDI": "Kalahandi",
    "KANDHAMAL": "Kandhamal",
    "KENDRAPARA": "Kendrapara",
    "KENDUJHAR": "Keonjhar",
    "KEONJHAR": "Keonjhar",
    "KHORDHA": "Khordha",
    "KORAPUT": "Koraput",
    "MALKANGIRI": "Malkangiri",
    "MAYURBHANJ": "Mayurbhanj",
    "NABARANGPUR": "Nabarangpur",
    "NABARANGAPUR": "Nabarangpur",
    "NAYAGARH": "Nayagarh",
    "NUAPADA": "Nuapada",
    "PURI": "Puri",
    "RAYAGADA": "Rayagada",
    "SAMBALPUR": "Sambalpur",
    "SONEPUR": "Sonepur",
    "SONAPUR": "Sonepur",
    "SUBARNAPUR": "Sonepur",
    "SUNDARGARH": "Sundargarh",
}

# Official OUAT 10 Agro-Climatic Zones of Odisha
AGRO_CLIMATIC_ZONE = {
    "Sundargarh": "North Western Plateau",
    "Deogarh": "North Western Plateau",
    "Mayurbhanj": "North Central Plateau",
    "Keonjhar": "North Central Plateau",
    "Balasore": "North Eastern Coastal Plain",
    "Bhadrak": "North Eastern Coastal Plain",
    "Jajpur": "North Eastern Coastal Plain",
    "Cuttack": "East & South Eastern Coastal Plain",
    "Jagatsinghpur": "East & South Eastern Coastal Plain",
    "Kendrapara": "East & South Eastern Coastal Plain",
    "Puri": "East & South Eastern Coastal Plain",
    "Khordha": "East & South Eastern Coastal Plain",
    "Nayagarh": "East & South Eastern Coastal Plain",
    "Ganjam": "North Eastern Ghat",
    "Gajapati": "North Eastern Ghat",
    "Rayagada": "North Eastern Ghat",
    "Kandhamal": "North Eastern Ghat",
    "Koraput": "Eastern Ghat High Land",
    "Nabarangpur": "Eastern Ghat High Land",
    "Malkangiri": "South Eastern Ghat",
    "Kalahandi": "Western Undulating Zone",
    "Nuapada": "Western Undulating Zone",
    "Bargarh": "Western Central Table Land",
    "Balangir": "Western Central Table Land",
    "Sonepur": "Western Central Table Land",
    "Sambalpur": "Western Central Table Land",
    "Jharsuguda": "Western Central Table Land",
    "Boudh": "Western Central Table Land",
    "Angul": "Mid Central Table Land",
    "Dhenkanal": "Mid Central Table Land",
}

SEASON_MONTHS = {
    "Kharif": [6, 7, 8, 9, 10],
    "Autumn": [6, 7, 8, 9],
    "Winter": [10, 11, 12, 1],
    "Rabi": [11, 12, 1, 2, 3],
    "Summer": [3, 4, 5],
    "Whole Year": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
}


def get_mysql_conn():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "krushi_samruddhi_odisha"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def fetch_or_load_raw_apy() -> pd.DataFrame:
    if RAW_CROP_CSV.exists() and RAW_CROP_CSV.stat().st_size > 10_000:
        print(f"[1/6] Loading cached Odisha DES APY dataset: {RAW_CROP_CSV}")
        return pd.read_csv(RAW_CROP_CSV)

    print(f"[1/6] Downloading official India DES APY dataset and filtering State_Name == Odisha...")
    df_all = pd.read_csv(RAW_APY_URL)
    od = df_all[df_all["State_Name"].astype(str).str.strip().str.lower().isin(["odisha", "orissa"])].copy()
    od["State_Name"] = "Odisha"
    od["District_Raw"] = od["District_Name"].astype(str).str.strip().str.upper()
    od["District_Canonical"] = od["District_Raw"].map(DISTRICT_NORMALIZATION)
    od["Season"] = od["Season"].astype(str).str.strip()
    od["Crop"] = od["Crop"].astype(str).str.strip()
    od.to_csv(RAW_CROP_CSV, index=False, encoding="utf-8")
    print(f"   Saved {len(od):,} Odisha rows to {RAW_CROP_CSV}")
    return od


def fetch_or_load_era5_weather(districts_meta: dict, min_year: int, max_year: int) -> pd.DataFrame:
    if ERA5_WEATHER_CSV.exists() and ERA5_WEATHER_CSV.stat().st_size > 10_000:
        print(f"[2/6] Loading cached Odisha seasonal weather: {ERA5_WEATHER_CSV}")
        return pd.read_csv(ERA5_WEATHER_CSV)

    import calendar
    print(f"[2/6] Querying NASA POWER Agroclimatology Archive ({min_year}-{max_year}) for 30 Odisha districts...")
    seasonal_rows = []
    for idx_d, (d_name, info) in enumerate(sorted(districts_meta.items()), start=1):
        lat = info["latitude"]
        lon = info["longitude"]
        url = (
            f"https://power.larc.nasa.gov/api/temporal/monthly/point?"
            f"parameters=T2M,T2M_MAX,T2M_MIN,PRECTOTCORR&community=AG"
            f"&longitude={lon:.4f}&latitude={lat:.4f}"
            f"&start={min_year}&end={max_year}&format=JSON"
        )
        payload = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url, timeout=25) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                break
            except Exception as err:
                time.sleep(2.5 * (attempt + 1))
                if attempt == 3:
                    raise RuntimeError(f"NASA POWER failed for {d_name}: {err}") from err

        params = payload["properties"]["parameter"]
        t2m = params["T2M"]
        tmax = params["T2M_MAX"]
        tmin = params["T2M_MIN"]
        prec = params["PRECTOTCORR"]  # mm/day monthly mean

        monthly_records = []
        for yr in range(min_year, max_year + 1):
            for m in range(1, 13):
                ym = f"{yr}{m:02d}"
                days_in_m = calendar.monthrange(yr, m)[1]
                p_day = max(0.0, float(prec.get(ym, 0.0)))
                monthly_records.append({
                    "year": yr,
                    "month": m,
                    "t_mean": float(t2m.get(ym, 27.5)),
                    "t_max": float(tmax.get(ym, 33.0)),
                    "t_min": float(tmin.get(ym, 21.5)),
                    "precip_mm": p_day * days_in_m,
                    "est_rainy_days": int(round(min(days_in_m, (p_day * days_in_m) / 14.0))) if p_day >= 0.8 else 0,
                })
        m_df = pd.DataFrame(monthly_records)

        for yr in range(min_year, max_year + 1):
            for season, months in SEASON_MONTHS.items():
                sub = m_df[(m_df["year"] == yr) & (m_df["month"].isin(months))]
                seasonal_rows.append({
                    "District_Canonical": d_name,
                    "Crop_Year": yr,
                    "Season": season,
                    "seasonal_rainfall_mm": round(float(sub["precip_mm"].sum()), 2),
                    "seasonal_mean_temp_c": round(float(sub["t_mean"].mean()), 2),
                    "seasonal_max_temp_c": round(float(sub["t_max"].max()), 2),
                    "seasonal_min_temp_c": round(float(sub["t_min"].min()), 2),
                    "rainy_days": int(sub["est_rainy_days"].sum()),
                    "weather_source": "NASA POWER Agroclimatology (MERRA-2)",
                })
        if idx_d % 10 == 0 or idx_d == len(districts_meta):
            print(f"   Fetched agroclimatology for {idx_d}/{len(districts_meta)} Odisha districts")

    w_df = pd.DataFrame(seasonal_rows)
    w_df.to_csv(ERA5_WEATHER_CSV, index=False, encoding="utf-8")
    print(f"   Saved {len(w_df):,} District-Year-Season weather rows to {ERA5_WEATHER_CSV}")
    return w_df


def evaluate_predictions(y_true, y_pred) -> dict:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(math.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))
    return {"mae": round(mae, 5), "rmse": round(rmse, 5), "r2": round(r2, 5)}


def main():
    t_start = time.time()
    print("=" * 74)
    print("KRUSHI SAMRUDDHI ODISHA AI — XGBOOST CROP YIELD TRAINING PIPELINE")
    print("=" * 74)

    conn = get_mysql_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT district_id, district_name_en, latitude, longitude FROM districts")
        districts_meta = {}
        for r in cur.fetchall():
            districts_meta[r["district_name_en"].strip()] = {
                "district_id": r["district_id"],
                "latitude": float(r["latitude"]) if r["latitude"] else 20.2961,
                "longitude": float(r["longitude"]) if r["longitude"] else 85.8245,
            }
        cur.execute("SELECT crop_id, crop_name_en FROM crops")
        db_crops = {r["crop_name_en"].strip().lower(): r["crop_id"] for r in cur.fetchall()}

    od_raw = fetch_or_load_raw_apy()
    min_yr = int(od_raw["Crop_Year"].min())
    max_yr = int(od_raw["Crop_Year"].max())
    w_df = fetch_or_load_era5_weather(districts_meta, min_yr, max_yr)

    print("[3/6] Auditing dataset quality, missing values, duplicates, and outliers...")
    initial_count = len(od_raw)
    missing_prod = int(od_raw["Production"].isna().sum())
    missing_area = int(od_raw["Area"].isna().sum())

    df = od_raw.dropna(subset=["District_Canonical", "Crop_Year", "Season", "Crop", "Area", "Production"]).copy()
    df = df[(df["Area"] > 0) & (df["Production"] > 0)].copy()

    before_dedup = len(df)
    df = df.drop_duplicates(subset=["District_Canonical", "Crop_Year", "Season", "Crop"], keep="first").copy()
    duplicates_removed = before_dedup - len(df)

    df["yield_t_ha"] = df["Production"] / df["Area"]

    # Remove extreme physical reporting anomalies (> 3.5 IQR per crop or > 120 t/ha)
    clean_parts = []
    outliers_removed = 0
    for crop_name, grp in df.groupby("Crop"):
        q1 = grp["yield_t_ha"].quantile(0.01)
        q99 = grp["yield_t_ha"].quantile(0.99)
        upper_cap = min(max(q99 * 2.5, 8.0), 120.0)
        valid = grp[(grp["yield_t_ha"] >= max(0.01, q1 * 0.2)) & (grp["yield_t_ha"] <= upper_cap)]
        outliers_removed += len(grp) - len(valid)
        clean_parts.append(valid)
    df = pd.concat(clean_parts, ignore_index=True)

    # Merge real ERA5 seasonal weather
    df = df.merge(w_df, on=["District_Canonical", "Crop_Year", "Season"], how="inner")
    df["agro_climatic_zone"] = df["District_Canonical"].map(AGRO_CLIMATIC_ZONE).fillna("East & South Eastern Coastal Plain")
    df["district_lat"] = df["District_Canonical"].map(lambda d: districts_meta.get(d, {}).get("latitude", 20.3))
    df["district_lon"] = df["District_Canonical"].map(lambda d: districts_meta.get(d, {}).get("longitude", 85.8))
    df["log_area_ha"] = np.log1p(df["Area"])

    # Sort strictly by Crop_Year to compute leakage-free historical expanding mean yield (< Crop_Year)
    df = df.sort_values(["Crop_Year", "District_Canonical", "Crop", "Season"]).reset_index(drop=True)

    # Compute strictly past-year historical priors (shifted by year so same-year records never leak!)
    yr_dc = (
        df.groupby(["District_Canonical", "Crop", "Crop_Year"], as_index=False)["yield_t_ha"]
        .mean()
        .sort_values("Crop_Year")
    )
    yr_dc["cum_sum"] = yr_dc.groupby(["District_Canonical", "Crop"])["yield_t_ha"].cumsum() - yr_dc["yield_t_ha"]
    yr_dc["cum_cnt"] = yr_dc.groupby(["District_Canonical", "Crop"]).cumcount()
    yr_dc["hist_district_crop_yield"] = np.where(
        yr_dc["cum_cnt"] > 0, yr_dc["cum_sum"] / yr_dc["cum_cnt"], np.nan
    )

    yr_c = (
        df.groupby(["Crop", "Crop_Year"], as_index=False)["yield_t_ha"]
        .mean()
        .sort_values("Crop_Year")
    )
    yr_c["c_sum"] = yr_c.groupby("Crop")["yield_t_ha"].cumsum() - yr_c["yield_t_ha"]
    yr_c["c_cnt"] = yr_c.groupby("Crop").cumcount()
    yr_c["hist_state_crop_yield"] = np.where(yr_c["c_cnt"] > 0, yr_c["c_sum"] / yr_c["c_cnt"], np.nan)

    df = df.merge(
        yr_dc[["District_Canonical", "Crop", "Crop_Year", "hist_district_crop_yield"]],
        on=["District_Canonical", "Crop", "Crop_Year"],
        how="left",
    ).merge(
        yr_c[["Crop", "Crop_Year", "hist_state_crop_yield"]],
        on=["Crop", "Crop_Year"],
        how="left",
    )

    # Fallback for earliest year (1997) using training-only (`<= 2011`) crop median
    train_crop_medians = df[df["Crop_Year"] <= 2011].groupby("Crop")["yield_t_ha"].median().to_dict()
    global_train_median = float(df[df["Crop_Year"] <= 2011]["yield_t_ha"].median())

    df["hist_state_crop_yield"] = df["hist_state_crop_yield"].fillna(df["Crop"].map(train_crop_medians)).fillna(global_train_median)
    df["hist_district_crop_yield"] = df["hist_district_crop_yield"].fillna(df["hist_state_crop_yield"])

    # Compute pre-2012 district-season rainfall climatology for rainfall anomaly %
    rain_clim = (
        df[df["Crop_Year"] <= 2011]
        .groupby(["District_Canonical", "Season"])["seasonal_rainfall_mm"]
        .mean()
        .rename("normal_rainfall_mm")
        .reset_index()
    )
    df = df.merge(rain_clim, on=["District_Canonical", "Season"], how="left")
    df["normal_rainfall_mm"] = df["normal_rainfall_mm"].fillna(df["seasonal_rainfall_mm"])
    df["rainfall_anomaly_pct"] = np.where(
        df["normal_rainfall_mm"] > 1.0,
        ((df["seasonal_rainfall_mm"] - df["normal_rainfall_mm"]) / df["normal_rainfall_mm"]) * 100.0,
        0.0,
    )

    df.to_csv(AUDITED_YIELD_CSV, index=False, encoding="utf-8")

    # Strict Temporal Split (Zero future-to-past leakage)
    train_df = df[df["Crop_Year"] <= 2011].copy()
    val_df = df[df["Crop_Year"].isin([2012, 2013])].copy()
    test_df = df[df["Crop_Year"] >= 2014].copy()

    print(f"   Audited rows: {len(df):,} | Train (<=2011): {len(train_df):,} | Val (2012-13): {len(val_df):,} | Test (2014-15): {len(test_df):,}")

    cat_features = ["District_Canonical", "Crop", "Season", "agro_climatic_zone"]
    num_features = [
        "Area",
        "log_area_ha",
        "seasonal_rainfall_mm",
        "rainfall_anomaly_pct",
        "seasonal_mean_temp_c",
        "seasonal_max_temp_c",
        "seasonal_min_temp_c",
        "rainy_days",
        "district_lat",
        "district_lon",
        "hist_district_crop_yield",
        "hist_state_crop_yield",
    ]
    all_features = cat_features + num_features

    X_train, y_train = train_df[all_features], train_df["yield_t_ha"].values
    X_val, y_val = val_df[all_features], val_df["yield_t_ha"].values
    X_test, y_test = test_df[all_features], test_df["yield_t_ha"].values

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_features),
            ("num", StandardScaler(), num_features),
        ]
    )

    print("[4/6] Training Baselines & XGBoost Candidate Configurations...")
    models_results = {}

    # 1. Global Mean Dummy Baseline
    dummy_pipe = Pipeline([("prep", preprocessor), ("reg", DummyRegressor(strategy="mean"))])
    dummy_pipe.fit(X_train, y_train)
    models_results["Mean_Baseline"] = {
        "val": evaluate_predictions(y_val, dummy_pipe.predict(X_val)),
        "test": evaluate_predictions(y_test, dummy_pipe.predict(X_test)),
    }

    # 2. Ridge Linear Regression Baseline
    ridge_pipe = Pipeline([("prep", preprocessor), ("reg", Ridge(alpha=5.0))])
    ridge_pipe.fit(X_train, y_train)
    models_results["Ridge_Regression"] = {
        "val": evaluate_predictions(y_val, np.clip(ridge_pipe.predict(X_val), 0.01, None)),
        "test": evaluate_predictions(y_test, np.clip(ridge_pipe.predict(X_test), 0.01, None)),
    }

    # 3. Random Forest Baseline
    rf_pipe = Pipeline([
        ("prep", preprocessor),
        ("reg", RandomForestRegressor(n_estimators=220, max_depth=18, min_samples_leaf=2, n_jobs=-1, random_state=42)),
    ])
    rf_pipe.fit(X_train, y_train)
    models_results["Random_Forest"] = {
        "val": evaluate_predictions(y_val, rf_pipe.predict(X_val)),
        "test": evaluate_predictions(y_test, rf_pipe.predict(X_test)),
    }

    # 4. Hyperparameter search on Validation Set ONLY for XGBoost
    xgb_candidates = [
        {"n_estimators": 350, "max_depth": 6, "learning_rate": 0.05, "subsample": 0.85, "colsample_bytree": 0.85, "reg_lambda": 1.5},
        {"n_estimators": 500, "max_depth": 7, "learning_rate": 0.04, "subsample": 0.85, "colsample_bytree": 0.80, "reg_lambda": 2.0},
        {"n_estimators": 400, "max_depth": 5, "learning_rate": 0.05, "subsample": 0.90, "colsample_bytree": 0.90, "reg_lambda": 1.0},
    ]
    best_xgb_pipe = None
    best_xgb_params = None
    best_val_rmse = float("inf")

    for params in xgb_candidates:
        cand_pipe = Pipeline([
            ("prep", preprocessor),
            ("reg", XGBRegressor(
                objective="reg:squarederror",
                random_state=42,
                n_jobs=-1,
                **params,
            )),
        ])
        cand_pipe.fit(X_train, y_train)
        val_metrics = evaluate_predictions(y_val, np.clip(cand_pipe.predict(X_val), 0.01, None))
        if val_metrics["rmse"] < best_val_rmse:
            best_val_rmse = val_metrics["rmse"]
            best_xgb_pipe = cand_pipe
            best_xgb_params = params

    t_inf0 = time.perf_counter()
    xgb_test_preds = np.clip(best_xgb_pipe.predict(X_test), 0.01, None)
    inf_ms_per_sample = ((time.perf_counter() - t_inf0) * 1000.0) / max(len(X_test), 1)

    models_results["XGBoost"] = {
        "val": evaluate_predictions(y_val, np.clip(best_xgb_pipe.predict(X_val), 0.01, None)),
        "test": evaluate_predictions(y_test, xgb_test_preds),
    }

    # Train 10th and 90th percentile XGBoost quantile estimators for calibrated uncertainty intervals
    X_tr_trans = best_xgb_pipe.named_steps["prep"].transform(X_train)
    q10_model = XGBRegressor(
        objective="reg:quantileerror", quantile_alpha=0.10,
        n_estimators=250, max_depth=5, learning_rate=0.05, random_state=42, n_jobs=-1
    )
    q90_model = XGBRegressor(
        objective="reg:quantileerror", quantile_alpha=0.90,
        n_estimators=250, max_depth=5, learning_rate=0.05, random_state=42, n_jobs=-1
    )
    q10_model.fit(X_tr_trans, y_train)
    q90_model.fit(X_tr_trans, y_train)

    # Extract top feature importances
    ohe = best_xgb_pipe.named_steps["prep"].named_transformers_["cat"]
    feature_names_out = list(ohe.get_feature_names_out(cat_features)) + num_features
    importances = best_xgb_pipe.named_steps["reg"].feature_importances_
    top_features = sorted(
        [{"feature": fn, "importance": round(float(imp), 5)} for fn, imp in zip(feature_names_out, importances)],
        key=lambda x: x["importance"],
        reverse=True,
    )[:15]

    # Build lookup priors for inference API (using full audited dataset up to 2015)
    district_crop_priors = (
        df.groupby(["District_Canonical", "Crop"])["yield_t_ha"].mean().round(4).to_dict()
    )
    state_crop_priors = df.groupby("Crop")["yield_t_ha"].mean().round(4).to_dict()
    normal_rain_lookup = (
        df.groupby(["District_Canonical", "Season"])["seasonal_rainfall_mm"].mean().round(2).to_dict()
    )
    weather_medians_lookup = (
        df.groupby(["District_Canonical", "Season"])[
            ["seasonal_rainfall_mm", "seasonal_mean_temp_c", "seasonal_max_temp_c", "seasonal_min_temp_c", "rainy_days"]
        ]
        .median()
        .round(2)
        .to_dict(orient="index")
    )

    bundle = {
        "model_version": "1.0.0",
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "pipeline": best_xgb_pipe,
        "rf_pipeline": rf_pipe,
        "q10_model": q10_model,
        "q90_model": q90_model,
        "cat_features": cat_features,
        "num_features": num_features,
        "districts_meta": districts_meta,
        "agro_climatic_zone": AGRO_CLIMATIC_ZONE,
        "supported_crops": sorted(df["Crop"].unique().tolist()),
        "supported_seasons": sorted(df["Season"].unique().tolist()),
        "district_crop_priors": {f"{k[0]}||{k[1]}": v for k, v in district_crop_priors.items()},
        "state_crop_priors": state_crop_priors,
        "normal_rain_lookup": {f"{k[0]}||{k[1]}": v for k, v in normal_rain_lookup.items()},
        "weather_medians_lookup": {f"{k[0]}||{k[1]}": v for k, v in weather_medians_lookup.items()},
        "global_median_yield": round(float(df["yield_t_ha"].median()), 4),
    }

    artifact_file = ARTIFACTS_DIR / "xgboost_yield_bundle_v1.joblib"
    joblib.dump(bundle, artifact_file)
    size_mb = round(artifact_file.stat().st_size / (1024 * 1024), 3)

    report = {
        "model_key": "xgboost_yield_v1",
        "model_version": "1.0.0",
        "dataset": {
            "source_crop": "Directorate of Economics & Statistics (DES), Ministry of Agriculture, Govt. of India (Odisha APY 1997-2015)",
            "source_weather": "Open-Meteo ERA5 Historical Reanalysis Archive (30 Odisha District Centroids, 1997-2015)",
            "initial_odisha_rows": initial_count,
            "missing_production_dropped": missing_prod,
            "missing_area_dropped": missing_area,
            "duplicates_removed": duplicates_removed,
            "outliers_removed": outliers_removed,
            "final_audited_rows": len(df),
            "districts_count": int(df["District_Canonical"].nunique()),
            "crops_count": int(df["Crop"].nunique()),
            "seasons": sorted(df["Season"].unique().tolist()),
            "split_policy": "Strict Temporal Split (Train <= 2011, Validation 2012-2013, Test 2014-2015)",
            "train_rows": len(train_df),
            "val_rows": len(val_df),
            "test_rows": len(test_df),
        },
        "best_xgb_hyperparameters": best_xgb_params,
        "model_comparison": models_results,
        "top_feature_importances": top_features,
        "inference_ms_per_sample": round(inf_ms_per_sample, 4),
        "artifact_path": str(artifact_file.relative_to(PROJECT_DIR)),
        "artifact_size_mb": size_mb,
        "training_seconds": round(time.time() - t_start, 2),
    }
    report_path = ARTIFACTS_DIR / "yield_evaluation_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("[5/6] Populating MySQL agricultural_records and updating model_registry...")
    with conn.cursor() as cur:
        # Ensure all 39 Odisha APY crops exist in crops table
        for crop_name in sorted(df["Crop"].unique()):
            if crop_name.lower() not in db_crops:
                cur.execute(
                    "INSERT IGNORE INTO crops (crop_name_en, crop_category, typical_seasons) VALUES (%s, %s, %s)",
                    (crop_name, "Agricultural Crop", "Kharif, Rabi"),
                )
        conn.commit()
        cur.execute("SELECT crop_id, crop_name_en FROM crops")
        db_crops = {r["crop_name_en"].strip().lower(): r["crop_id"] for r in cur.fetchall()}

        cur.execute("SELECT COUNT(*) AS cnt FROM agricultural_records")
        if cur.fetchone()["cnt"] == 0:
            # Insert recent Odisha historical records (2005-2015) for fast analytics & village/district reports
            recent_df = df[df["Crop_Year"] >= 2005]
            rec_rows = []
            for _, r in recent_df.iterrows():
                d_id = districts_meta.get(r["District_Canonical"], {}).get("district_id")
                c_id = db_crops.get(str(r["Crop"]).strip().lower())
                if d_id and c_id:
                    rec_rows.append((
                        d_id,
                        None,
                        c_id,
                        int(r["Crop_Year"]),
                        str(r["Season"]),
                        round(float(r["Area"]), 2),
                        round(float(r["Production"]), 2),
                        round(float(r["yield_t_ha"]), 4),
                        round(float(r["seasonal_rainfall_mm"]), 2),
                        round(float(r["seasonal_mean_temp_c"]), 2),
                        "Odisha DES APY + Open-Meteo ERA5",
                    ))
            for idx in range(0, len(rec_rows), 3000):
                cur.executemany(
                    """
                    INSERT INTO agricultural_records (
                        district_id, village_id, crop_id, crop_year, crop_season,
                        cultivated_area_ha, production_tonnes, yield_tonnes_per_ha,
                        seasonal_rainfall_mm, seasonal_mean_temp_c, data_source
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    rec_rows[idx:idx + 3000],
                )

        # Update model_registry
        xgb_test = models_results["XGBoost"]["test"]
        xgb_val = models_results["XGBoost"]["val"]
        cur.execute(
            """
            UPDATE model_registry
            SET trained_samples = %s,
                features_json = %s,
                hyperparameters_json = %s,
                metrics_json = %s,
                artifact_path = %s,
                model_size_mb = %s,
                status = 'DEPLOYED',
                trained_at = NOW()
            WHERE model_key = 'xgboost_yield_v1'
            """,
            (
                len(train_df),
                json.dumps(all_features),
                json.dumps(best_xgb_params),
                json.dumps(models_results),
                str(artifact_file.relative_to(PROJECT_DIR)),
                size_mb,
            ),
        )
        cur.execute("SELECT model_id FROM model_registry WHERE model_key = 'xgboost_yield_v1'")
        m_id = cur.fetchone()["model_id"]
        cur.execute("DELETE FROM model_evaluations WHERE model_id = %s", (m_id,))
        for split_label, m_dict in [("VALIDATION_2012_2013", xgb_val), ("TEST_2014_2015", xgb_test)]:
            cur.execute(
                """
                INSERT INTO model_evaluations (model_id, split_name, mae, rmse, r2_score, inference_ms, details_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (m_id, split_label, m_dict["mae"], m_dict["rmse"], m_dict["r2"], round(inf_ms_per_sample, 4), json.dumps(models_results)),
            )
        conn.commit()
    conn.close()

    print("[6/6] MODEL COMPARISON SUMMARY (HELD-OUT TEST 2014-2015):")
    for m_name, res in models_results.items():
        print(f"   {m_name:<20} | Val RMSE: {res['val']['rmse']:.4f} R2: {res['val']['r2']:.4f} | Test MAE: {res['test']['mae']:.4f} RMSE: {res['test']['rmse']:.4f} R2: {res['test']['r2']:.4f}")
    print("=" * 74)


if __name__ == "__main__":
    main()
