"""
One-shot verified migration from local MySQL 8.0 (`krushi_samruddhi_odisha`)
to MongoDB Atlas using MongoDB Schema Design Extended Reference patterns +
native 2dsphere GeoJSON village coordinates + atomic sequence counters.

Usage:
    cd PROJECT/backend
    venv\\Scripts\\python.exe ..\\database\\migrate_mysql_to_mongodb.py
"""

from __future__ import annotations

import datetime as dt
import decimal
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(dotenv_path=BACKEND_DIR / ".env")

from database import db, ensure_indexes, mongo_client, severity_to_rank  # noqa: E402


def _py_val(val):
    if isinstance(val, decimal.Decimal):
        return float(val)
    if isinstance(val, dt.datetime):
        return val
    if isinstance(val, dt.date):
        return val.isoformat()
    return val


def _parse_json_field(val):
    if val is None or isinstance(val, (dict, list)):
        return val
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        try:
            return json.loads(s)
        except Exception:
            return val
    return val


def _bulk_replace(col_name: str, docs: list[dict], batch_size: int = 2500):
    col = db[col_name]
    col.delete_many({})
    if not docs:
        print(f"  [OK] {col_name:24s} :     0 docs (collection ready)")
        return
    for i in range(0, len(docs), batch_size):
        col.insert_many(docs[i : i + batch_size], ordered=False)
    actual = col.count_documents({})
    print(f"  [OK] {col_name:24s} : {actual:6,d} docs uploaded")
    assert actual == len(docs), f"Mismatch in {col_name}: expected {len(docs)}, got {actual}"


def main():
    t0 = time.time()
    print("=== Connecting to MongoDB Atlas ===")
    mongo_client.admin.command("ping")
    print(f"Connected to MongoDB Atlas database: {db.name}")

    mysql_host = os.getenv("MYSQL_HOST", "127.0.0.1")
    mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user = os.getenv("MYSQL_USER", "root")
    mysql_pass = os.getenv("MYSQL_PASSWORD", "")
    mysql_db = os.getenv("MYSQL_DATABASE", "krushi_samruddhi_odisha")
    mysql_uri = (
        f"mysql+pymysql://{mysql_user}:{quote_plus(mysql_pass)}"
        f"@{mysql_host}:{mysql_port}/{mysql_db}?charset=utf8mb4"
    )
    sql_engine = create_engine(mysql_uri, connect_args={"charset": "utf8mb4"})

    print("\n=== Reading all 18 tables from local MySQL 8.0 ===")
    with sql_engine.connect() as conn:
        roles_raw = [dict(r) for r in conn.execute(text("SELECT * FROM roles ORDER BY role_id")).mappings().all()]
        districts_raw = [dict(r) for r in conn.execute(text("SELECT * FROM districts ORDER BY district_id")).mappings().all()]
        blocks_raw = [dict(r) for r in conn.execute(text("SELECT * FROM blocks ORDER BY block_id")).mappings().all()]
        gps_raw = [dict(r) for r in conn.execute(text("SELECT * FROM gram_panchayats ORDER BY gp_id")).mappings().all()]
        villages_raw = [dict(r) for r in conn.execute(text("SELECT * FROM villages ORDER BY village_id")).mappings().all()]
        users_raw = [dict(r) for r in conn.execute(text("SELECT * FROM users ORDER BY user_id")).mappings().all()]
        crops_raw = [dict(r) for r in conn.execute(text("SELECT * FROM crops ORDER BY crop_id")).mappings().all()]
        agri_raw = [dict(r) for r in conn.execute(text("SELECT * FROM agricultural_records ORDER BY record_id")).mappings().all()]
        weather_raw = [dict(r) for r in conn.execute(text("SELECT * FROM weather_data ORDER BY weather_id")).mappings().all()]
        alerts_raw = [dict(r) for r in conn.execute(text("SELECT * FROM risk_alerts ORDER BY alert_id")).mappings().all()]
        models_raw = [dict(r) for r in conn.execute(text("SELECT * FROM model_registry ORDER BY model_id")).mappings().all()]
        evals_raw = [dict(r) for r in conn.execute(text("SELECT * FROM model_evaluations ORDER BY eval_id")).mappings().all()]
        yield_raw = [dict(r) for r in conn.execute(text("SELECT * FROM yield_predictions ORDER BY prediction_id")).mappings().all()]
        rl_raw = [dict(r) for r in conn.execute(text("SELECT * FROM rl_recommendations ORDER BY recommendation_id")).mappings().all()]
        disease_raw = [dict(r) for r in conn.execute(text("SELECT * FROM disease_predictions ORDER BY disease_pred_id")).mappings().all()]
        sathi_raw = [dict(r) for r in conn.execute(text("SELECT * FROM sathi_conversations ORDER BY message_id")).mappings().all()]
        logs_raw = [dict(r) for r in conn.execute(text("SELECT * FROM user_activity_logs ORDER BY log_id")).mappings().all()]
        inquiries_raw = [dict(r) for r in conn.execute(text("SELECT * FROM farmer_inquiries ORDER BY inquiry_id")).mappings().all()]

    # Lookup maps for MongoDB Extended Reference denormalization
    role_map = {int(r["role_id"]): r for r in roles_raw}
    dist_map = {int(d["district_id"]): d for d in districts_raw}
    block_map = {int(b["block_id"]): b for b in blocks_raw}
    gp_map = {int(g["gp_id"]): g for g in gps_raw}
    crop_map = {int(c["crop_id"]): c for c in crops_raw}

    # 1. roles
    roles_docs = []
    for r in roles_raw:
        doc = {k: _py_val(v) for k, v in r.items()}
        doc["role_id"] = int(doc["role_id"])
        doc["permissions_json"] = _parse_json_field(doc.get("permissions_json"))
        roles_docs.append(doc)

    # 2. districts
    districts_docs = []
    for d in districts_raw:
        doc = {k: _py_val(v) for k, v in d.items()}
        doc["district_id"] = int(doc["district_id"])
        districts_docs.append(doc)

    # 3. blocks (+ district extended ref)
    blocks_docs = []
    for b in blocks_raw:
        doc = {k: _py_val(v) for k, v in b.items()}
        doc["block_id"] = int(doc["block_id"])
        doc["district_id"] = int(doc["district_id"])
        d_ref = dist_map.get(doc["district_id"], {})
        doc["district_name_en"] = d_ref.get("district_name_en")
        doc["district_name_or"] = d_ref.get("district_name_or")
        blocks_docs.append(doc)

    # 4. gram_panchayats (+ block & district extended ref)
    gps_docs = []
    for g in gps_raw:
        doc = {k: _py_val(v) for k, v in g.items()}
        doc["gp_id"] = int(doc["gp_id"])
        doc["block_id"] = int(doc["block_id"])
        b_ref = block_map.get(doc["block_id"], {})
        d_id = int(b_ref["district_id"]) if b_ref.get("district_id") is not None else None
        d_ref = dist_map.get(d_id, {}) if d_id is not None else {}
        doc["block_name_en"] = b_ref.get("block_name_en")
        doc["block_name_or"] = b_ref.get("block_name_or")
        doc["district_id"] = d_id
        doc["district_name_en"] = d_ref.get("district_name_en")
        doc["district_name_or"] = d_ref.get("district_name_or")
        gps_docs.append(doc)

    # 5. villages (+ gp/block/district extended ref + 2dsphere GeoJSON location!)
    villages_docs = []
    village_lookup = {}
    for v in villages_raw:
        doc = {k: _py_val(v) for k, v in v.items()}
        doc["village_id"] = int(doc["village_id"])
        doc["gp_id"] = int(doc["gp_id"])
        gp_ref = gp_map.get(doc["gp_id"], {})
        b_id = int(gp_ref["block_id"]) if gp_ref.get("block_id") is not None else None
        b_ref = block_map.get(b_id, {}) if b_id is not None else {}
        d_id = int(b_ref["district_id"]) if b_ref.get("district_id") is not None else None
        d_ref = dist_map.get(d_id, {}) if d_id is not None else {}
        doc["gp_name_en"] = gp_ref.get("gp_name_en")
        doc["gp_name_or"] = gp_ref.get("gp_name_or")
        doc["block_id"] = b_id
        doc["block_name_en"] = b_ref.get("block_name_en")
        doc["block_name_or"] = b_ref.get("block_name_or")
        doc["district_id"] = d_id
        doc["district_name_en"] = d_ref.get("district_name_en")
        doc["district_name_or"] = d_ref.get("district_name_or")
        if doc.get("latitude") is not None and doc.get("longitude") is not None:
            doc["location"] = {
                "type": "Point",
                "coordinates": [float(doc["longitude"]), float(doc["latitude"])],
            }
        villages_docs.append(doc)
        village_lookup[doc["village_id"]] = doc

    # 6. users (+ role & district extended ref)
    users_docs = []
    for u in users_raw:
        doc = {k: _py_val(v) for k, v in u.items()}
        doc["user_id"] = int(doc["user_id"])
        doc["role_id"] = int(doc["role_id"])
        doc["notifications_enabled"] = bool(doc.get("notifications_enabled", True))
        doc["is_active"] = bool(doc.get("is_active", True))
        r_ref = role_map.get(doc["role_id"], {})
        doc["role_name"] = r_ref.get("role_name")
        doc["role_name_or"] = r_ref.get("role_name_or")
        d_ref = dist_map.get(int(doc["district_id"])) if doc.get("district_id") is not None else None
        doc["district_name_en"] = d_ref.get("district_name_en") if d_ref else None
        users_docs.append(doc)

    # 7. crops
    crops_docs = []
    for c in crops_raw:
        doc = {k: _py_val(v) for k, v in c.items()}
        doc["crop_id"] = int(doc["crop_id"])
        crops_docs.append(doc)

    # 8. agricultural_records (+ district & crop extended ref)
    agri_docs = []
    for ar in agri_raw:
        doc = {k: _py_val(v) for k, v in ar.items()}
        doc["record_id"] = int(doc["record_id"])
        doc["district_id"] = int(doc["district_id"])
        doc["crop_id"] = int(doc["crop_id"])
        doc["crop_year"] = int(doc["crop_year"])
        d_ref = dist_map.get(doc["district_id"], {})
        c_ref = crop_map.get(doc["crop_id"], {})
        doc["district_name_en"] = d_ref.get("district_name_en")
        doc["crop_name_en"] = c_ref.get("crop_name_en")
        doc["crop_name_or"] = c_ref.get("crop_name_or")
        agri_docs.append(doc)

    # 9. weather_data (+ village & district extended ref)
    weather_docs = []
    for w in weather_raw:
        doc = {k: _py_val(v) for k, v in w.items()}
        doc["weather_id"] = int(doc["weather_id"])
        doc["village_id"] = int(doc["village_id"])
        doc["raw_payload"] = _parse_json_field(doc.get("raw_payload"))
        v_ref = village_lookup.get(doc["village_id"], {})
        doc["village_name_en"] = v_ref.get("village_name_en")
        doc["village_name_or"] = v_ref.get("village_name_or")
        doc["district_id"] = v_ref.get("district_id")
        doc["district_name_en"] = v_ref.get("district_name_en")
        doc["district_name_or"] = v_ref.get("district_name_or")
        weather_docs.append(doc)

    # 10. risk_alerts (+ village/gp/block/district extended ref + severity_rank + alert_day)
    alerts_docs = []
    for a in alerts_raw:
        doc = {k: _py_val(v) for k, v in a.items()}
        doc["alert_id"] = int(doc["alert_id"])
        doc["village_id"] = int(doc["village_id"])
        doc["is_verified_advisory"] = bool(doc.get("is_verified_advisory", False))
        doc["severity_rank"] = severity_to_rank(doc.get("severity"))
        adate = doc.get("alert_date")
        doc["alert_day"] = adate.strftime("%Y-%m-%d") if isinstance(adate, dt.datetime) else str(adate or "")[:10]
        v_ref = village_lookup.get(doc["village_id"], {})
        doc["village_name_en"] = v_ref.get("village_name_en")
        doc["village_name_or"] = v_ref.get("village_name_or")
        doc["gp_id"] = v_ref.get("gp_id")
        doc["gp_name_en"] = v_ref.get("gp_name_en")
        doc["block_id"] = v_ref.get("block_id")
        doc["block_name_en"] = v_ref.get("block_name_en")
        doc["district_id"] = v_ref.get("district_id")
        doc["district_name_en"] = v_ref.get("district_name_en")
        doc["district_name_or"] = v_ref.get("district_name_or")
        alerts_docs.append(doc)

    # 11. model_registry & model_evaluations
    models_docs = []
    for m in models_raw:
        doc = {k: _py_val(v) for k, v in m.items()}
        doc["model_id"] = int(doc["model_id"])
        for jf in ("features_json", "hyperparameters_json", "metrics_json"):
            doc[jf] = _parse_json_field(doc.get(jf))
        models_docs.append(doc)

    evals_docs = []
    for ev in evals_raw:
        doc = {k: _py_val(v) for k, v in ev.items()}
        doc["eval_id"] = int(doc["eval_id"])
        doc["model_id"] = int(doc["model_id"])
        doc["details_json"] = _parse_json_field(doc.get("details_json"))
        evals_docs.append(doc)

    # 12. yield_predictions
    yield_docs = []
    for yp in yield_raw:
        doc = {k: _py_val(v) for k, v in yp.items()}
        doc["prediction_id"] = int(doc["prediction_id"])
        doc["input_summary_json"] = _parse_json_field(doc.get("input_summary_json"))
        d_ref = dist_map.get(int(doc["district_id"])) if doc.get("district_id") is not None else None
        v_ref = village_lookup.get(int(doc["village_id"])) if doc.get("village_id") is not None else None
        doc["district_name_en"] = d_ref.get("district_name_en") if d_ref else None
        doc["district_name_or"] = d_ref.get("district_name_or") if d_ref else None
        doc["village_name_en"] = v_ref.get("village_name_en") if v_ref else None
        yield_docs.append(doc)

    # 13. rl_recommendations
    rl_docs = []
    for rl in rl_raw:
        doc = {k: _py_val(v) for k, v in rl.items()}
        doc["recommendation_id"] = int(doc["recommendation_id"])
        doc["irrigation_available"] = bool(doc.get("irrigation_available", True))
        doc["is_simulation_based"] = bool(doc.get("is_simulation_based", True))
        doc["expected_outcome_json"] = _parse_json_field(doc.get("expected_outcome_json"))
        v_ref = village_lookup.get(int(doc["village_id"])) if doc.get("village_id") is not None else None
        doc["village_name_en"] = v_ref.get("village_name_en") if v_ref else None
        rl_docs.append(doc)

    # 14. disease_predictions
    disease_docs = []
    for dp in disease_raw:
        doc = {k: _py_val(v) for k, v in dp.items()}
        doc["disease_pred_id"] = int(doc["disease_pred_id"])
        doc["secondary_model_json"] = _parse_json_field(doc.get("secondary_model_json"))
        disease_docs.append(doc)

    # 15. sathi_conversations
    sathi_docs = []
    for sc in sathi_raw:
        doc = {k: _py_val(v) for k, v in sc.items()}
        doc["message_id"] = int(doc["message_id"])
        doc["tools_used_json"] = _parse_json_field(doc.get("tools_used_json"))
        sathi_docs.append(doc)

    # 16. user_activity_logs
    logs_docs = []
    for lg in logs_raw:
        doc = {k: _py_val(v) for k, v in lg.items()}
        doc["log_id"] = int(doc["log_id"])
        doc["details_json"] = _parse_json_field(doc.get("details_json"))
        logs_docs.append(doc)

    # 17. farmer_inquiries
    inquiries_docs = []
    for fi in inquiries_raw:
        doc = {k: _py_val(v) for k, v in fi.items()}
        doc["inquiry_id"] = int(doc["inquiry_id"])
        inquiries_docs.append(doc)

    print("\n=== Uploading all 18 collections to MongoDB Atlas ===")
    collections_payload = [
        ("roles", roles_docs, "role_id"),
        ("districts", districts_docs, "district_id"),
        ("blocks", blocks_docs, "block_id"),
        ("gram_panchayats", gps_docs, "gp_id"),
        ("villages", villages_docs, "village_id"),
        ("users", users_docs, "user_id"),
        ("crops", crops_docs, "crop_id"),
        ("agricultural_records", agri_docs, "record_id"),
        ("weather_data", weather_docs, "weather_id"),
        ("risk_alerts", alerts_docs, "alert_id"),
        ("model_registry", models_docs, "model_id"),
        ("model_evaluations", evals_docs, "eval_id"),
        ("yield_predictions", yield_docs, "prediction_id"),
        ("rl_recommendations", rl_docs, "recommendation_id"),
        ("disease_predictions", disease_docs, "disease_pred_id"),
        ("sathi_conversations", sathi_docs, "message_id"),
        ("user_activity_logs", logs_docs, "log_id"),
        ("farmer_inquiries", inquiries_docs, "inquiry_id"),
    ]

    counters_docs = []
    total_uploaded = 0
    for col_name, docs, pk_field in collections_payload:
        _bulk_replace(col_name, docs)
        total_uploaded += len(docs)
        max_id = max((int(d[pk_field]) for d in docs), default=0)
        counters_docs.append({"_id": pk_field, "seq": max_id})

    db["counters"].delete_many({})
    db["counters"].insert_many(counters_docs)
    print(f"  [OK] {'counters':24s} : {len(counters_docs):6,d} sequence trackers initialized")

    print("\n=== Creating MongoDB Atlas unique, compound & 2dsphere GIS indexes ===")
    ensure_indexes()
    print("[OK] All MongoDB Atlas indexes created successfully!")

    elapsed = time.time() - t0
    print(f"\n=== MIGRATION COMPLETE: {total_uploaded:,d} total documents across 18 collections in {elapsed:.1f}s ===")


if __name__ == "__main__":
    main()
