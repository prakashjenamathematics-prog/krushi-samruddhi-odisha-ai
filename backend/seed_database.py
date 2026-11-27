import csv
import json
import os
from pathlib import Path
from collections import defaultdict

import pymysql
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

from project_paths import BACKEND_DIR, PROJECT_DIR

load_dotenv(BACKEND_DIR / ".env")

MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "krushi_samruddhi_odisha")

SCHEMA_SQL = PROJECT_DIR / "database" / "schema.sql"
VILLAGE_MASTER_CSV = BACKEND_DIR / "odia_mapping" / "village_odia_master.csv"
GP_MASTER_CSV = BACKEND_DIR / "odia_mapping" / "gp_odia_master.csv"
GIS_COORD_CSV = BACKEND_DIR / "gis_village_coordinates.csv"

DISTRICT_ODIA_VERIFIED = {
    1: "ଯାଜପୁର",
    2: "ଭଦ୍ରକ",
    3: "ବାଲେଶ୍ୱର",
    4: "କେନ୍ଦୁଝର",
    5: "ପୁରୀ",
    6: "କଟକ",
    7: "ଅନୁଗୁଳ",
    8: "ବଲାଙ୍ଗୀର",
    9: "ବରଗଡ଼",
    10: "ବୌଦ୍ଧ",
    11: "ଦେବଗଡ଼",
    12: "ଢେଙ୍କାନାଳ",
    13: "ଗଜପତି",
    14: "ଗଞ୍ଜାମ",
    15: "ଜଗତସିଂହପୁର",
    16: "ଝାରସୁଗୁଡ଼ା",
    17: "କଳାହାଣ୍ଡି",
    18: "କନ୍ଧମାଳ",
    19: "କେନ୍ଦ୍ରାପଡ଼ା",
    20: "କେନ୍ଦୁଝର",
    21: "ଖୋର୍ଦ୍ଧା",
    22: "କୋରାପୁଟ",
    23: "ମାଲକାନଗିରି",
    24: "ମୟୂରଭଞ୍ଜ",
    25: "ନବରଙ୍ଗପୁର",
    26: "ନୟାଗଡ଼",
    27: "ନୂଆପଡ଼ା",
    28: "ରାୟଗଡ଼ା",
    29: "ସମ୍ବଲପୁର",
    30: "ସୁବର୍ଣ୍ଣପୁର (ସୋନପୁର)",
    31: "ସୁନ୍ଦରଗଡ଼",
}

GP_ODIA_VERIFIED = {
    17: "ରସୁଲପୁର", 18: "ନରସିଂହପୁର", 25: "ବରାବାଟି",
    3356: "ଅର୍ଥଙ୍ଗା", 3357: "ଅଟଳପୁର", 3358: "ବଡକଇଁଚି", 3359: "ବାହାଦଳପୁର",
    3360: "ବନ୍ଧାଦିହା", 3361: "ଭବାନୀପୁର (ଭୁବନ)", 3362: "ଭୋଟକା", 3363: "ବ୍ରହ୍ମବରଦା",
    3364: "ଗନ୍ଧନ", 3365: "ଗଙ୍ଗାଧରପୁର", 3366: "ଜାବରା", 3367: "କଳନା",
    3368: "ଖମଣ", 3369: "ଲକ୍ଷ୍ମୀନଗର", 3370: "ମୁଗୁପାଳ", 3371: "ମହେଶ୍ୱରପୁର",
    3372: "ମଙ୍ଗରାଜପୁର", 3373: "ନାଥୁଆବର", 3374: "ଓଡ଼ିସୋ", 3375: "ପହଙ୍ଗା",
    3376: "ପ୍ରଥମାଖଣ୍ଡି", 3377: "ରହମ୍ବା", 3378: "ରାଜେନ୍ଦ୍ରପୁର", 3379: "ରାଉତରାପୁର",
    3380: "ସାମନ୍ତରାପୁର", 3381: "ସିଂହାପୁର", 3382: "ଶ୍ରୀବନ୍ତପୁର", 3383: "ଟିକରପଡ଼ା",
}


def execute_sql_script(conn, sql_path: Path):
    text = sql_path.read_text(encoding="utf-8")
    statements = []
    current = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
    with conn.cursor() as cur:
        for stmt in statements:
            try:
                cur.execute(stmt)
            except pymysql.err.OperationalError as e:
                # Ignore duplicate index creation errors (1061) on re-runs
                if e.args and e.args[0] == 1061:
                    continue
                raise
    conn.commit()


def main():
    print("=" * 72)
    print("KRUSHI SAMRUDDHI ODISHA AI — SAFE DATABASE INITIALIZATION & SEEDING")
    print("=" * 72)

    server_conn = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        charset="utf8mb4",
        autocommit=False,
    )

    try:
        print("[1/6] Applying schema.sql...")
        execute_sql_script(server_conn, SCHEMA_SQL)
    finally:
        server_conn.close()

    conn = pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )

    try:
        print("[2/6] Loading verified GIS coordinates & Census codes...")
        coord_by_vid = {}
        with GIS_COORD_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                vid = int(row["village_id"])
                coord_by_vid[vid] = row

        print("[3/6] Restoring Odisha Districts, Blocks, Gram Panchayats, and 49,413 Villages...")
        districts = {}
        blocks = {}
        gps = {}
        villages = []
        district_coords = defaultdict(list)

        with GP_MASTER_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                did = int(r["district_id"])
                bid = int(r["block_id"])
                gid = int(r["gp_id"])
                districts[did] = (
                    did,
                    r["district_name_en"].strip(),
                    DISTRICT_ODIA_VERIFIED.get(did, r["district_name_or"].strip() or None),
                )
                blocks[bid] = (
                    bid,
                    did,
                    r["block_name_en"].strip(),
                    r["block_name_or"].strip() or None,
                    None,
                )
                gp_or = GP_ODIA_VERIFIED.get(gid, r["gp_name_or"].strip() or None)
                gps[gid] = (
                    gid,
                    bid,
                    r["gp_name_en"].strip(),
                    gp_or,
                    r["lgd_gp_code"].strip() or None,
                )

        seen_lgd = set()
        with VILLAGE_MASTER_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                vid = int(r["village_id"])
                did = int(r["district_id"])
                bid = int(r["block_id"])
                gid = int(r["gp_id"])

                if did not in districts:
                    districts[did] = (
                        did,
                        r["district_name_en"].strip(),
                        DISTRICT_ODIA_VERIFIED.get(did, r["district_name_or"].strip() or None),
                    )
                if bid not in blocks:
                    blocks[bid] = (
                        bid,
                        did,
                        r["block_name_en"].strip(),
                        r["block_name_or"].strip() or None,
                        None,
                    )
                if gid not in gps:
                    gps[gid] = (
                        gid,
                        bid,
                        r["gp_name_en"].strip(),
                        GP_ODIA_VERIFIED.get(gid, r["gp_name_or"].strip() or None),
                        None,
                    )

                c_info = coord_by_vid.get(vid, {})
                lgd_raw = (r["lgd_code"] or c_info.get("lgd_code") or "").strip()
                lgd_val = lgd_raw if lgd_raw and lgd_raw not in seen_lgd else None
                if lgd_val:
                    seen_lgd.add(lgd_val)

                census_raw = (c_info.get("census_code") or r["census_code"] or "").strip()
                census_val = census_raw if census_raw else None

                lat_raw = (c_info.get("latitude") or r["latitude"] or "").strip()
                lon_raw = (c_info.get("longitude") or r["longitude"] or "").strip()
                lat_val = float(lat_raw) if lat_raw else None
                lon_val = float(lon_raw) if lon_raw else None

                if lat_val is not None and lon_val is not None:
                    district_coords[did].append((lat_val, lon_val))

                gis_cat = (c_info.get("gis_village_category") or "").strip() or None
                villages.append((
                    vid,
                    gid,
                    r["village_name_en"].strip(),
                    r["village_name_or"].strip() or None,
                    lgd_val,
                    census_val,
                    gis_cat,
                    lat_val,
                    lon_val,
                ))

        district_rows = []
        for did, name_en, name_or in sorted(districts.values()):
            pts = district_coords.get(did, [])
            if pts:
                d_lat = round(sum(p[0] for p in pts) / len(pts), 7)
                d_lon = round(sum(p[1] for p in pts) / len(pts), 7)
            else:
                d_lat, d_lon = None, None
            district_rows.append((did, name_en, name_or, d_lat, d_lon))

        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO districts (district_id, district_name_en, district_name_or, latitude, longitude)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    district_name_or = COALESCE(VALUES(district_name_or), district_name_or),
                    latitude = COALESCE(VALUES(latitude), latitude),
                    longitude = COALESCE(VALUES(longitude), longitude)
                """,
                district_rows,
            )

            cur.executemany(
                """
                INSERT INTO blocks (block_id, district_id, block_name_en, block_name_or, lgd_block_code)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    block_name_or = COALESCE(VALUES(block_name_or), block_name_or)
                """,
                sorted(blocks.values()),
            )

            cur.executemany(
                """
                INSERT INTO gram_panchayats (gp_id, block_id, gp_name_en, gp_name_or, lgd_gp_code)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    gp_name_or = COALESCE(VALUES(gp_name_or), gp_name_or),
                    lgd_gp_code = COALESCE(VALUES(lgd_gp_code), lgd_gp_code)
                """,
                sorted(gps.values()),
            )

            batch_size = 5000
            for start in range(0, len(villages), batch_size):
                batch = villages[start:start + batch_size]
                cur.executemany(
                    """
                    INSERT INTO villages (
                        village_id, gp_id, village_name_en, village_name_or,
                        lgd_code, census_code, gis_category, latitude, longitude
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        village_name_or = COALESCE(VALUES(village_name_or), village_name_or),
                        census_code = COALESCE(VALUES(census_code), census_code),
                        gis_category = COALESCE(VALUES(gis_category), gis_category),
                        latitude = COALESCE(VALUES(latitude), latitude),
                        longitude = COALESCE(VALUES(longitude), longitude)
                    """,
                    batch,
                )
        conn.commit()
        print(f"   Districts: {len(district_rows)} | Blocks: {len(blocks)} | GPs: {len(gps)} | Villages: {len(villages)}")

        print("[4/6] Seeding RBAC Roles & Default Demo Accounts...")
        roles_data = [
            (1, "Administrator", "ପ୍ରଶାସକ", "Full system, user, master data, and model administration",
             json.dumps(["all", "admin", "manage_users", "manage_master_data", "manage_alerts", "run_ai", "export_reports"])),
            (2, "Agricultural Officer", "କୃଷି ଅଧିକାରୀ", "District/village agricultural monitoring, risk alert management, and field advisories",
             json.dumps(["view_dashboard", "manage_alerts", "manage_master_data", "run_ai", "export_reports"])),
            (3, "Researcher", "ଗବେଷକ", "AI/ML/RL/DL analytics, dataset/model evaluation, and research data export",
             json.dumps(["view_dashboard", "view_research", "run_ai", "export_reports"])),
            (4, "Farmer", "କୃଷକ", "Village weather, risk alerts, crop yield, RL guidance, leaf disease scan, and SATHI assistant",
             json.dumps(["view_dashboard", "run_ai", "use_sathi"])),
        ]
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO roles (role_id, role_name, role_name_or, description, permissions_json)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    role_name_or = VALUES(role_name_or),
                    description = VALUES(description),
                    permissions_json = VALUES(permissions_json)
                """,
                roles_data,
            )

            # Pick a real Khordha / Angul village for default context
            cur.execute("SELECT district_id FROM districts WHERE district_name_en LIKE 'Khordha%' OR district_name_en LIKE 'Cuttack%' LIMIT 1")
            d_row = cur.fetchone()
            default_did = d_row["district_id"] if d_row else 7
            cur.execute(
                """
                SELECT v.village_id FROM villages v
                JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                JOIN blocks b ON gp.block_id = b.block_id
                WHERE b.district_id = %s AND v.latitude IS NOT NULL
                LIMIT 1
                """,
                (default_did,),
            )
            v_row = cur.fetchone()
            default_vid = v_row["village_id"] if v_row else 49424

            demo_users = [
                ("admin", "admin@krushiodisha.in", "Admin@123", 1, "Dr. Subrat Mohanty", "ଡ. ସୁବ୍ରତ ମହାନ୍ତି", "9437000001", "or", default_did, default_vid),
                ("officer", "officer@krushiodisha.in", "Officer@123", 2, "Smt. Priyanka Panda", "ଶ୍ରୀମତୀ ପ୍ରିୟଙ୍କା ପଣ୍ଡା", "9437000002", "or", default_did, default_vid),
                ("researcher", "researcher@krushiodisha.in", "Research@123", 3, "Prof. Debashishahoo", "ପ୍ରଫେସର ଦେବାଶିଷ ସାହୁ", "9437000003", "en", default_did, default_vid),
                ("farmer", "farmer@krushiodisha.in", "Farmer@123", 4, "Bidyadhar Behera", "ବିଦ୍ୟାଧର ବେହେରା", "9437000004", "or", default_did, default_vid),
            ]
            for uname, email, raw_pw, rid, fname_en, fname_or, phone, lang, did, vid in demo_users:
                pw_hash = generate_password_hash(raw_pw)
                cur.execute(
                    """
                    INSERT INTO users (
                        role_id, username, email, password_hash, full_name, full_name_or,
                        phone, preferred_language, district_id, village_id, is_active
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                    ON DUPLICATE KEY UPDATE
                        full_name_or = VALUES(full_name_or),
                        district_id = COALESCE(district_id, VALUES(district_id)),
                        village_id = COALESCE(village_id, VALUES(village_id))
                    """,
                    (rid, uname, email, pw_hash, fname_en, fname_or, phone, lang, did, vid),
                )
        conn.commit()

        print("[5/6] Seeding Odisha Crops & Initial Model Registry...")
        crops_seed = [
            ("Rice", "ଧାନ", "Cereal", "Kharif, Rabi, Autumn, Winter, Summer", 1200, 20.0, 35.0),
            ("Moong(Green Gram)", "ମୁଗ", "Pulse", "Rabi, Summer, Kharif", 350, 22.0, 34.0),
            ("Urad", "ବିରି", "Pulse", "Kharif, Rabi", 400, 22.0, 34.0),
            ("Groundnut", "ଚିନାବାଦାମ", "Oilseed", "Kharif, Rabi", 500, 22.0, 32.0),
            ("Maize", "ମକା", "Cereal", "Kharif, Rabi", 550, 18.0, 32.0),
            ("Ragi", "ମାଣ୍ଡିଆ", "Cereal", "Kharif, Rabi", 400, 20.0, 32.0),
            ("Sesamum", "ରାଶି", "Oilseed", "Kharif, Rabi, Summer", 350, 24.0, 35.0),
            ("Rapeseed &Mustard", "ସୋରିଷ", "Oilseed", "Rabi", 300, 15.0, 28.0),
            ("Potato", "ଆଳୁ", "Vegetable", "Rabi, Winter", 500, 14.0, 26.0),
            ("Sugarcane", "ଆଖୁ", "Cash Crop", "Whole Year", 1800, 21.0, 35.0),
            ("Arhar/Tur", "ହରଡ଼", "Pulse", "Kharif", 600, 20.0, 34.0),
            ("Horse-gram", "କୁଳଥି", "Pulse", "Rabi, Kharif", 300, 20.0, 32.0),
            ("Wheat", "ଗହମ", "Cereal", "Rabi", 450, 14.0, 26.0),
            ("Tomato", "ଟମାଟୋ", "Vegetable", "Rabi, Kharif", 600, 18.0, 30.0),
            ("Bell Pepper", "ଶିମଲା ଲଙ୍କା", "Vegetable", "Rabi", 550, 18.0, 28.0),
        ]
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO crops (crop_name_en, crop_name_or, crop_category, typical_seasons, water_requirement_mm, optimal_temp_min, optimal_temp_max)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    crop_name_or = VALUES(crop_name_or),
                    typical_seasons = VALUES(typical_seasons)
                """,
                crops_seed,
            )

            models_seed = [
                ("xgboost_yield_v1", "Odisha Crop Yield Estimator (XGBoost)", "ML_YIELD", "XGBoost Regressor", "1.0.0",
                 "Odisha DES APY + Open-Meteo ERA5 Seasonal Weather", "yield_tonnes_per_ha", "NOT TRAINED",
                 "District-season historical yield trained on official Odisha DES APY records (1997-2015) paired with ERA5 seasonal meteorology."),
                ("rl_agro_policy_v1", "Odisha Resource-Efficient Agro-Management Agent", "RL_DECISION", "PPO / DQN / A2C (Stable-Baselines3)", "1.0.0",
                 "Odisha Agronomic Crop-Water-Nutrient Gymnasium MDP (Simulation)", "cumulative_agronomic_reward", "NOT TRAINED",
                 "SIMULATION-BASED RL MODEL: Trained on a documented FAO-56 inspired soil-moisture and nutrient balance simulation; requires field trials before prescriptive use."),
                ("efficientnet_disease_v1", "Plant Leaf Disease Classifier (EfficientNet-B0)", "DL_DISEASE", "EfficientNet-B0 (Transfer Learning)", "1.0.0",
                 "Audited PlantVillage + PlantDoc + RiceLeafDiseaseBD (50 Canonical Classes)", "canonical_crop_disease", "NOT TRAINED",
                 "AI visual screening tool trained on 50 canonical crop-disease classes; field lighting/background variations require agronomic confirmation."),
                ("mobilenetv3_disease_v1", "Lightweight Leaf Disease Classifier (MobileNetV3-Large)", "DL_DISEASE", "MobileNetV3-Large (Transfer Learning)", "1.0.0",
                 "Audited PlantVillage + PlantDoc + RiceLeafDiseaseBD (50 Canonical Classes)", "canonical_crop_disease", "NOT TRAINED",
                 "Edge-optimized CNN trained on 50 canonical crop-disease classes; slightly lower capacity than EfficientNet in exchange for faster inference."),
            ]
            for mkey, mname, mtype, algo, ver, dset, tgt, st, lim in models_seed:
                cur.execute(
                    """
                    INSERT INTO model_registry (model_key, model_name, model_type, algorithm, version, dataset_name, target_name, status, limitations)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        model_name = VALUES(model_name),
                        dataset_name = VALUES(dataset_name)
                    """,
                    (mkey, mname, mtype, algo, ver, dset, tgt, st, lim),
                )
        conn.commit()

        print("[6/6] Verifying Final Database Counts...")
        with conn.cursor() as cur:
            for tbl in ["districts", "blocks", "gram_panchayats", "villages", "roles", "users", "crops", "model_registry"]:
                cur.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}")
                print(f"   Table {tbl:<20}: {cur.fetchone()['cnt']:,} rows")
            cur.execute("SELECT SUM(census_code IS NOT NULL) AS c_ok, SUM(latitude IS NOT NULL AND longitude IS NOT NULL) AS g_ok FROM villages")
            vc = cur.fetchone()
            print(f"   Villages with Census code: {int(vc['c_ok']):,} | Villages with WGS84 coordinates: {int(vc['g_ok']):,}")

        print("=" * 72)
        print("DATABASE INITIALIZATION & SEEDING COMPLETED SUCCESSFULLY")
        print("=" * 72)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
